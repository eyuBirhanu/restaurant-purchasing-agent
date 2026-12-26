"""Purchase orders: drafting from the plan, the gate, sending, receipts and edits."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import sign_approval_link
from app.models import (
    ApprovalLink,
    GoodsReceipt,
    Item,
    ItemSupplier,
    OrderLine,
    PurchaseOrder,
    Restaurant,
    Supplier,
)
from app.services import google, ledger, mailer, policy
from app.services.common import local_today, log, money, qty
from app.services.forecast import PlanLine

SENDABLE = ("draft", "awaiting_approval", "approved")


def next_number(db: Session, restaurant_id: str) -> int:
    return (
        db.scalar(
            select(func.max(PurchaseOrder.number)).where(
                PurchaseOrder.restaurant_id == restaurant_id
            )
        )
        or 0
    ) + 1


def create_draft(
    db: Session,
    restaurant: Restaurant,
    supplier: Supplier,
    lines: list[PlanLine],
    today: date,
    key: str,
    run_key: str | None,
    reason: str,
) -> PurchaseOrder:
    existing = db.scalar(select(PurchaseOrder).where(PurchaseOrder.idempotency_key == key))
    if existing:
        return existing
    order = PurchaseOrder(
        restaurant_id=restaurant.id,
        supplier_id=supplier.id,
        number=next_number(db, restaurant.id),
        idempotency_key=key,
        run_key=run_key,
        order_date=today,
        expected_delivery=today + timedelta(days=supplier.lead_time_days),
        reason=reason,
    )
    for p in lines:
        calc = p.calculation() | {
            "item_name": p.item.name,
            "unit": p.item.unit,
            "agreed_price": float(p.agreed_price),
        }
        order.lines.append(
            OrderLine(
                item_id=p.item.id,
                quantity=p.order_quantity,
                unit_price=p.unit_price,
                calculation=calc,
            )
        )
    order.total = money(
        sum((Decimal(line.quantity) * Decimal(line.unit_price) for line in order.lines), Decimal(0))
    )
    db.add(order)
    db.flush()
    return order


def order_email(db: Session, restaurant: Restaurant, order: PurchaseOrder) -> tuple[str, str]:
    supplier = db.get(Supplier, order.supplier_id)
    rows = []
    for line in order.lines:
        item = db.get(Item, line.item_id)
        rows.append(
            f"- {item.name}: {qty(line.quantity).normalize():f} {item.unit} "
            f"× ETB {money(line.unit_price):,} = ETB "
            f"{money(Decimal(line.quantity) * Decimal(line.unit_price)):,}"
        )
    subject = f"Purchase order #{order.number} from {restaurant.name}"
    body = (
        f"Hello {supplier.contact_name or supplier.name},\n\n"
        f"Please deliver the following on {order.expected_delivery:%A %d %B %Y}:\n\n"
        + "\n".join(rows)
        + f"\n\nTotal: ETB {money(order.total):,}\n\n"
        "Please reply to confirm, or tell us if any quantity or delivery date will change.\n\n"
        f"Thank you,\n{restaurant.name}\n(sent by our purchasing assistant)"
    )
    return subject, body


def try_send(
    db: Session, restaurant: Restaurant, order: PurchaseOrder, actor: str, run_id: str | None = None
) -> policy.GateDecision:
    """Runs the gate. If allowed, emails the supplier and adds the delivery to the calendar."""
    if order.status not in SENDABLE:
        raise AppError(409, "not_sendable", f"Order #{order.number} is already {order.status}.")
    today = local_today(restaurant)
    decision = policy.gate(db, restaurant, order, today)
    order.policy_result = policy.evaluate(db, restaurant, order, today).as_dict() | {
        "decision": decision.via
    }
    if not decision.allowed:
        if decision.via == "denied":
            order.status = "rejected"
        else:
            order.status = "awaiting_approval"
        return decision
    order.status = "approved"
    supplier = db.get(Supplier, order.supplier_id)
    subject, body = order_email(db, restaurant, order)
    email = mailer.draft(
        db,
        restaurant,
        f"po:{order.id}:v{order.version}",
        "purchase_order",
        supplier.email,
        subject,
        body,
        order_id=order.id,
    )
    # Saved together with the claim, cleared on success: if the server stops, the order says so.
    order.last_error = f"Sending was interrupted. {mailer.CHECK_SENT} Then retry here."
    try:
        mailer.send(db, restaurant, email)
    except mailer.MailBusy as exc:  # don't touch an order another request is sending
        raise AppError(409, "sending", str(exc)) from exc
    except mailer.MailError as exc:
        order.last_error = str(exc)
        log(
            db,
            restaurant.id,
            actor,
            "order_send_failed",
            f"Order #{order.number} is approved but could not be emailed: {exc}",
            status="failed",
            run_id=run_id,
            order_id=order.id,
        )
        return decision
    order.status, order.sent_at, order.last_error = "sent", google.now(), None
    if decision.grant and decision.grant.mode == "once":
        decision.grant.used_at = google.now()  # an approval is used exactly once
    from app.services import margins

    margins.accept_prices(db, restaurant, order)
    order.gmail_message_id = email.provider_id
    log(
        db,
        restaurant.id,
        actor,
        "order_sent",
        f"Sent order #{order.number} to {supplier.name} (ETB {money(order.total):,}). "
        f"Permission: {decision.detail}",
        run_id=run_id,
        order_id=order.id,
        via=decision.via,
    )
    _add_calendar(db, restaurant, order, supplier)
    return decision


def _add_calendar(
    db: Session, restaurant: Restaurant, order: PurchaseOrder, supplier: Supplier
) -> None:
    cred = google.credential(db, restaurant.id)
    if not cred or not order.expected_delivery or order.calendar_event_id:
        return
    try:
        order.calendar_event_id = google.calendar_add_delivery(
            cred,
            f"Delivery: {supplier.name} (order #{order.number})",
            order.expected_delivery,
            f"Total ETB {money(order.total):,}. Confirm receipt in the app when it arrives.",
            event_id=f"po{order.id}"[:64],
        )
    except Exception:
        log(
            db,
            restaurant.id,
            "system",
            "calendar_failed",
            f"Could not add order #{order.number} to the calendar.",
            status="warning",
        )


def approval_link(db: Session, order: PurchaseOrder) -> str:
    link = ApprovalLink(order_id=order.id, expires_at=google.now() + timedelta(hours=24))
    db.add(link)
    db.flush()
    return f"{get_settings().public_web_url}/approve/{sign_approval_link(link.id)}"


def edit_line(
    db: Session,
    restaurant: Restaurant,
    order: PurchaseOrder,
    line_id: str,
    quantity: Decimal,
    by: str,
) -> PurchaseOrder:
    if order.status not in ("draft", "awaiting_approval", "approved"):
        raise AppError(409, "locked", "Sent orders can't be edited.")
    line = next((x for x in order.lines if x.id == line_id), None)
    if line is None:
        raise AppError(404, "not_found", "Order line not found.")
    if quantity < 0:
        raise AppError(422, "bad_quantity", "Quantity can't be negative.")
    old = line.quantity
    line.quantity = qty(quantity)
    order.total = money(
        sum((Decimal(x.quantity) * Decimal(x.unit_price) for x in order.lines), Decimal(0))
    )
    order.version += 1  # any earlier "allow once" approval no longer matches
    if order.status == "approved":
        order.status = "awaiting_approval"
    db.flush()
    order.policy_result = policy.evaluate(
        db, restaurant, order, local_today(restaurant)
    ).as_dict() | {"decision": "edited"}
    log(
        db,
        restaurant.id,
        "manager",
        "order_edited",
        f"Order #{order.number}: changed a quantity from {old} to {line.quantity}. "
        "Earlier approvals no longer apply.",
        order_id=order.id,
        by=by,
    )
    return order


def price_changes(db: Session, order: PurchaseOrder) -> list[dict]:
    """Lines priced differently from the agreement. Sending the order accepts the new price
    as the agreed one (margins.accept_prices), so the person is told before approving."""
    out = []
    for line in order.lines:
        p = db.scalar(
            select(ItemSupplier).where(
                ItemSupplier.item_id == line.item_id, ItemSupplier.supplier_id == order.supplier_id
            )
        )
        if p and money(p.agreed_price) != money(line.unit_price):
            item = db.get(Item, line.item_id)
            out.append(
                {
                    "item": item.name,
                    "unit": item.unit,
                    "agreed": money(p.agreed_price),
                    "new": money(line.unit_price),
                }
            )
    return out


def shortage_lines(db: Session, order: PurchaseOrder) -> list[dict]:
    """What arrived short on a recorded delivery, worked out from the receipt (not by the AI)."""
    out = []
    for line in order.lines:
        if line.received_quantity is None:
            continue
        missing = qty(line.quantity) - qty(line.received_quantity)
        if missing > 0:
            item = db.get(Item, line.item_id)
            out.append(
                {
                    "item": item.name,
                    "unit": item.unit,
                    "ordered": qty(line.quantity),
                    "received": qty(line.received_quantity),
                    "missing": missing,
                    "value": money(missing * Decimal(line.unit_price)),
                }
            )
    return out


def shortage_notice(db: Session, restaurant: Restaurant, order: PurchaseOrder):
    """Draft (once) the note telling the supplier what was missing. A person approves sending."""
    lines = shortage_lines(db, order)
    if not lines:
        return None
    supplier = db.get(Supplier, order.supplier_id)
    n = lambda d: f"{d.normalize():f}"  # noqa: E731
    body = (
        f"Hello {supplier.contact_name or supplier.name},\n\n"
        f"We received order #{order.number}, but some items were short:\n\n"
        + "\n".join(
            f"- {x['item']}: {n(x['received'])} of {n(x['ordered'])} {x['unit']} received "
            f"({n(x['missing'])} {x['unit']} missing)"
            for x in lines
        )
        + "\n\nPlease deliver the missing items, or invoice us only for what arrived. "
        "We check every invoice against what we received.\n\n"
        f"Thank you,\n{restaurant.name}"
    )
    return mailer.draft(
        db,
        restaurant,
        f"shortage:{order.id}",
        "shortage",
        supplier.email,
        f"Short delivery: order #{order.number}",
        body,
        order_id=order.id,
    )


def record_receipt(
    db: Session,
    restaurant: Restaurant,
    order: PurchaseOrder,
    received: dict[str, Decimal],
    by: str,
    note: str | None,
) -> GoodsReceipt:
    if order.status not in ("sent", "partly_received"):
        raise AppError(409, "not_receivable", "Only sent orders can be received.")
    if db.scalar(select(GoodsReceipt).where(GoodsReceipt.order_id == order.id)):
        raise AppError(409, "already_received", "This delivery was already recorded.")
    ids = {line.id for line in order.lines}
    if set(received) - ids:
        raise AppError(422, "unknown_line", "Some items aren't on this order.")
    if ids - set(received):
        raise AppError(
            422,
            "missing_lines",
            "Enter what arrived for every item on the order (0 if it didn't come).",
        )
    today = local_today(restaurant)
    receipt = GoodsReceipt(order_id=order.id, received_by=by, received_on=today, note=note)
    db.add(receipt)
    db.flush()
    short, over = [], []
    for line in order.lines:
        got = qty(received[line.id])
        if got < 0:
            raise AppError(422, "bad_quantity", "Received quantity can't be negative.")
        line.received_quantity = got
        item = db.get(Item, line.item_id)
        if got > 0:
            ledger.record(
                db,
                item,
                "delivery",
                got,
                today,
                "receipt",
                receipt.id,
                note=f"Order #{order.number}",
            )
        if got > Decimal(line.quantity):
            over.append(f"{item.name} {got:f} of {qty(line.quantity):f} {item.unit}")
        if got < Decimal(line.quantity):
            short.append(f"{item.name} {got:f} of {qty(line.quantity):f} {item.unit}")
    order.status = "partly_received" if short else "received"
    if short:
        db.flush()
        shortage_notice(db, restaurant, order)  # drafted now; the manager approves sending
    log(
        db,
        restaurant.id,
        "staff",
        "delivery_received",
        f"Order #{order.number} received"
        + (
            f"; short: {', '.join(short)}. A note to the supplier is ready for approval."
            if short
            else " in full."
        )
        + (f" More than ordered: {', '.join(over)}." if over else ""),
        status="warning" if short else "ok",
        order_id=order.id,
        by=by,
    )
    return receipt
