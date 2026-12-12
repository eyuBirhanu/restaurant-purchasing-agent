"""The policy engine and the approval gate. Enforced in code before anything is sent.

The AI has no tool that sends or approves. Only this module decides whether an order may go.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ApprovalGrant, ItemSupplier, PurchaseOrder, Restaurant, Supplier
from app.services.common import local_today, money
from app.services.google import now

LIMIT_CODES = {"single_order_limit", "daily_spend_limit"}
# What a broad permission ("this task", "until a time") may waive. Never an unapproved supplier,
# an emergency order or automatic sending turned off: those need "approve once" on that order.
WAIVABLE = LIMIT_CODES | {"price_rise"}


@dataclass
class PolicyResult:
    allowed: bool
    checks: list[dict] = field(default_factory=list)

    @property
    def reasons(self) -> list[dict]:
        return [c for c in self.checks if not c["ok"]]

    def as_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "checks": self.checks,
            "reasons": [c["detail"] for c in self.reasons],
        }


def evaluate(
    db: Session, restaurant: Restaurant, order: PurchaseOrder, today: date
) -> PolicyResult:
    supplier = db.get(Supplier, order.supplier_id)
    checks: list[dict] = []

    def check(code: str, ok: bool, detail: str) -> None:
        checks.append({"code": code, "ok": ok, "detail": detail})

    check(
        "auto_send",
        restaurant.auto_send_enabled,
        "Automatic sending is on."
        if restaurant.auto_send_enabled
        else "Automatic sending is turned off in Settings.",
    )
    if order.is_emergency:
        check("emergency", False, "Emergency orders always need your approval.")
    check(
        "approved_supplier",
        bool(supplier and supplier.approved),
        f"{supplier.name} is an approved supplier."
        if supplier and supplier.approved
        else f"{supplier.name if supplier else 'Supplier'} is not on the approved list.",
    )
    total = money(order.total)
    limit = money(restaurant.single_order_limit)
    check(
        "single_order_limit",
        total <= limit,
        f"Order total ETB {total:,} is within the ETB {limit:,} limit."
        if total <= limit
        else f"Order total ETB {total:,} is above the ETB {limit:,} single-order limit.",
    )
    spent = (
        db.scalar(
            select(func.coalesce(func.sum(PurchaseOrder.total), 0)).where(
                PurchaseOrder.restaurant_id == restaurant.id,
                PurchaseOrder.order_date == today,
                PurchaseOrder.status.in_(
                    ("approved", "sent", "partly_received", "received", "closed")
                ),
                PurchaseOrder.id != order.id,
            )
        )
        or 0
    )
    daily = money(restaurant.daily_spend_limit)
    after = money(Decimal(spent) + total)
    check(
        "daily_spend_limit",
        after <= daily,
        f"Today's spending would be ETB {after:,} of ETB {daily:,}."
        if after <= daily
        else f"Today's spending would reach ETB {after:,}, above the ETB {daily:,} daily limit.",
    )
    max_rise = Decimal(restaurant.max_price_rise_pct)
    for line in order.lines:
        price = db.scalar(
            select(ItemSupplier).where(
                ItemSupplier.item_id == line.item_id, ItemSupplier.supplier_id == order.supplier_id
            )
        )
        if not price or not price.agreed_price:
            continue
        rise = (Decimal(line.unit_price) - Decimal(price.agreed_price)) / Decimal(
            price.agreed_price
        )
        exact = rise * 100  # compare exactly; round only for the message
        rise_pct = exact.quantize(Decimal("0.1"))
        if exact > max_rise and rise_pct <= max_rise:
            rise_pct = exact.quantize(Decimal("0.01"))
        name = line.calculation.get("item_name", "item")
        if exact > max_rise:
            check(
                "price_rise",
                False,
                f"{name} price up {rise_pct}% (ETB {money(price.agreed_price)} → "
                f"ETB {money(line.unit_price)}), above the {max_rise.normalize():f}% limit.",
            )
    if not any(c["code"] == "price_rise" for c in checks):
        check("price_rise", True, f"No price rose more than {max_rise.normalize():f}%.")
    return PolicyResult(allowed=all(c["ok"] for c in checks), checks=checks)


@dataclass
class GateDecision:
    allowed: bool
    via: str  # policy | once | task | window | always | denied | held
    grant: ApprovalGrant | None
    detail: str


def _active(query, at: datetime):
    return query.where(ApprovalGrant.revoked_at.is_(None)).where(
        (ApprovalGrant.expires_at.is_(None)) | (ApprovalGrant.expires_at > at)
    )


def gate(db: Session, restaurant: Restaurant, order: PurchaseOrder, today: date) -> GateDecision:
    """May this order be sent right now? Policies first, then the manager's permissions."""
    at = now()
    base = select(ApprovalGrant).where(ApprovalGrant.restaurant_id == restaurant.id)
    denied = db.scalar(base.where(ApprovalGrant.mode == "deny", ApprovalGrant.order_id == order.id))
    if denied:
        return GateDecision(False, "denied", denied, "The manager denied this order.")
    result = evaluate(db, restaurant, order, today)
    if result.allowed:
        return GateDecision(True, "policy", None, "Within all spending rules.")
    once = db.scalar(
        _active(base, at).where(
            ApprovalGrant.mode == "once",
            ApprovalGrant.order_id == order.id,
            ApprovalGrant.order_version == order.version,
            ApprovalGrant.used_at.is_(None),
        )
    )
    if once:
        return GateDecision(True, "once", once, "Approved once by the manager.")
    codes = {c["code"] for c in result.reasons}
    if not codes <= WAIVABLE:  # supplier not approved, emergency, auto-send off: once only
        return GateDecision(False, "held", None, " ".join(c["detail"] for c in result.reasons))
    if order.run_key:
        task = db.scalar(
            _active(base, at).where(
                ApprovalGrant.mode == "task", ApprovalGrant.task_key == order.run_key
            )
        )
        if task:
            return GateDecision(True, "task", task, "Approved for this whole task.")
    window = db.scalar(
        _active(base, at).where(
            ApprovalGrant.mode == "window",
            ApprovalGrant.expires_at.is_not(None),
            (ApprovalGrant.supplier_id.is_(None))
            | (ApprovalGrant.supplier_id == order.supplier_id),
        )
    )
    if window:
        return GateDecision(True, "window", window, "Approved until a set time.")
    if codes <= LIMIT_CODES:
        always = db.scalar(
            _active(base, at).where(
                ApprovalGrant.mode == "always",
                ApprovalGrant.supplier_id == order.supplier_id,
                ApprovalGrant.max_amount >= order.total,
            )
        )
        if always:
            return GateDecision(True, "always", always, "Covered by a standing rule.")
    return GateDecision(False, "held", None, " ".join(c["detail"] for c in result.reasons))


def grant(
    db: Session,
    restaurant: Restaurant,
    order: PurchaseOrder,
    mode: str,
    by: str,
    hours: int | None = None,
    max_amount: Decimal | None = None,
    note: str | None = None,
) -> ApprovalGrant:
    g = ApprovalGrant(restaurant_id=restaurant.id, mode=mode, granted_by=by, note=note)
    if mode in ("once", "deny"):
        g.order_id, g.order_version = order.id, order.version
    elif mode == "task":
        g.task_key = order.run_key
        g.expires_at = now() + timedelta(hours=24)
    elif mode == "window":
        g.supplier_id = order.supplier_id
        g.expires_at = now() + timedelta(hours=max(1, min(hours or 8, 72)))
    elif mode == "always":
        g.supplier_id = order.supplier_id
        g.max_amount = money(max_amount if max_amount is not None else order.total)
    db.add(g)
    db.flush()
    return g


def covered_by(
    db: Session,
    restaurant: Restaurant,
    order: PurchaseOrder,
    mode: str,
    max_amount: Decimal | None = None,
) -> list[PurchaseOrder]:
    """Other held orders a new broad permission on `order` would also send, so the person
    sees them before confirming. Mirrors gate(): only orders held for waivable reasons."""
    if mode not in ("task", "window", "always"):
        return []
    today = local_today(restaurant)
    out = []
    for o in db.scalars(
        select(PurchaseOrder).where(
            PurchaseOrder.restaurant_id == restaurant.id,
            PurchaseOrder.status == "awaiting_approval",
            PurchaseOrder.id != order.id,
        )
    ):
        if mode == "task" and (not order.run_key or o.run_key != order.run_key):
            continue
        if mode in ("window", "always") and o.supplier_id != order.supplier_id:
            continue
        codes = {c["code"] for c in evaluate(db, restaurant, o, today).reasons}
        allowed = LIMIT_CODES if mode == "always" else WAIVABLE
        if not codes or not codes <= allowed:
            continue
        if mode == "always" and Decimal(o.total) > Decimal(max_amount or order.total):
            continue
        out.append(o)
    return sorted(out, key=lambda x: x.number)
