"""Actions the agent proposes in chat. Each proposal is validated and described precisely
(names resolved, amounts calculated) before the person sees it. Nothing changes until a
person confirms; app/api/agent_actions.py then runs the same checked code as the screens."""

import difflib
import re
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AgentAction,
    AgentRun,
    CreditRequest,
    Invoice,
    Item,
    ItemSupplier,
    MenuItem,
    OrderLine,
    OutboundEmail,
    PurchaseOrder,
    Restaurant,
    StockCount,
    StockMovement,
    Supplier,
)
from app.services.common import local_today, money, qty
from app.services.counts import REASONS
from app.services.invoices import match_item

RULES = {
    "single_order_limit": ("Single-order limit", "ETB"),
    "daily_spend_limit": ("Daily spending limit", "ETB"),
    "max_price_rise_pct": ("Maximum price rise", "%"),
    "auto_send_enabled": ("Send orders within the rules automatically", ""),
    "holiday_uplift_pct": ("Extra demand on public holidays", "%"),
    "rain_uplift_pct": ("Change in demand when rain is likely", "%"),
    "target_food_cost_pct": ("Dish food-cost target", "%"),
    "cash_budget": ("Cash available for purchases today", "ETB"),
}
MODES = {
    "once": "allow once",
    "task": "allow for this task",
    "window": "allow until a time",
    "always": "always allow (standing rule)",
    "deny": "deny",
}


class Invalid(Exception):
    """The request can't be turned into an action; the message goes back to the agent."""


def _best(name: str, options: dict[str, object], what: str):
    names = list(options)
    hit = difflib.get_close_matches(
        (name or "").lower(), [n.lower() for n in names], n=1, cutoff=0.6
    )
    if not hit:
        for n in names:
            if (name or "").lower() in n.lower():
                return options[n]
        raise Invalid(f"No {what} called '{name}'. Options: {', '.join(names)}.")
    return options[next(n for n in names if n.lower() == hit[0])]


def _num(value, what: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise Invalid(f"{what} must be a number.") from exc
    if d < 0:
        raise Invalid(f"{what} can't be negative.")
    return d


class Proposals:
    def __init__(
        self, db: Session, restaurant: Restaurant, user_email: str, role: str, run_id: str | None
    ):
        self.edited: set[str] = set()  # orders changed in this reply
        self.decided: set[str] = set()  # orders with a decision card in this reply
        self.db, self.r, self.user, self.role, self.run_id = (
            db,
            restaurant,
            user_email,
            role,
            run_id,
        )

    # ----- lookups -----
    def item(self, name: str) -> Item:
        items = list(self.db.scalars(select(Item).where(Item.restaurant_id == self.r.id)))
        found, _ = match_item(name or "", items)
        if not found:
            raise Invalid(f"No item called '{name}'. Items: {', '.join(i.name for i in items)}.")
        return found

    def order(self, number) -> PurchaseOrder:
        try:
            n = int(str(number).lstrip("#"))
        except ValueError as exc:
            raise Invalid("Give the order number, for example 2.") from exc
        o = self.db.scalar(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == self.r.id, PurchaseOrder.number == n
            )
        )
        if not o:
            raise Invalid(f"There is no order #{n}.")
        return o

    def supplier(self, name: str) -> Supplier:
        rows = self.db.scalars(select(Supplier).where(Supplier.restaurant_id == self.r.id))
        return _best(name, {s.name: s for s in rows}, "supplier")

    def dish(self, name: str) -> MenuItem:
        rows = self.db.scalars(select(MenuItem).where(MenuItem.restaurant_id == self.r.id))
        return _best(name, {m.name: m for m in rows}, "dish")

    def invoice(self, number: str) -> Invoice:
        rows = list(self.db.scalars(select(Invoice).where(Invoice.restaurant_id == self.r.id)))
        if not rows:
            raise Invalid("No invoices have been checked yet.")
        return _best(number, {i.invoice_number: i for i in rows}, "invoice")

    def _sup_name(self, o: PurchaseOrder) -> str:
        return self.db.get(Supplier, o.supplier_id).name

    def _conversation(self, run_id: str | None) -> str | None:
        run = self.db.get(AgentRun, run_id) if run_id else None
        return run.conversation_id if run else None

    # ----- create the pending action -----
    def _make(
        self,
        kind: str,
        params: dict,
        title: str,
        details: list[str],
        link: str | None,
        manager_only: bool = True,
    ) -> AgentAction:
        if manager_only and self.role != "manager":
            raise Invalid("Only the owner or manager can do this. Ask them to confirm it.")
        # The same request asked twice ("yes, do it"): in the same chat, point to the card
        # that is already waiting; from another chat, the newer card replaces the old one.
        chat = self._conversation(self.run_id)
        for earlier in self.db.scalars(
            select(AgentAction).where(
                AgentAction.restaurant_id == self.r.id,
                AgentAction.kind == kind,
                AgentAction.status == "pending",
            )
        ):
            if earlier.params != params:
                continue
            if chat and self._conversation(earlier.run_id) == chat:
                raise Invalid(
                    f"The card '{earlier.title}' is already waiting above. "
                    "Tell the person to press Confirm on it."
                )
            earlier.status, earlier.result = "cancelled", "Replaced by a newer proposal."
        a = AgentAction(
            restaurant_id=self.r.id,
            run_id=self.run_id,
            kind=kind,
            params=params,
            title=title[:255],
            details=details,
            link=link,
            manager_only=manager_only,
            proposed_by=self.user,
        )
        self.db.add(a)
        self.db.flush()
        return a

    def order_decision(self, order_number, mode: str, hours=None, max_amount=None) -> AgentAction:
        o = self.order(order_number)
        if mode not in MODES:
            raise Invalid(f"Mode must be one of: {', '.join(MODES)}.")
        if o.status not in ("awaiting_approval", "approved", "draft"):
            raise Invalid(
                f"Order #{o.number} is {o.status.replace('_', ' ')}; it doesn't need a decision."
            )
        details = [
            f"{self.db.get(Item, x.item_id).name}: {qty(x.quantity).normalize():f} "
            f"{self.db.get(Item, x.item_id).unit} × ETB {money(x.unit_price):,}"
            for x in o.lines
        ]
        details += [f"Held because: {r}" for r in (o.policy_result or {}).get("reasons", [])]
        from app.services import orders as order_service
        from app.services import policy

        if mode != "deny":
            details += [
                f"Approving makes ETB {x['new']:,}/{x['unit']} the new agreed price "
                f"for {x['item']}."
                for x in order_service.price_changes(self.db, o)
            ]
            also = policy.covered_by(
                self.db,
                self.r,
                o,
                mode,
                _num(max_amount, "Amount") if max_amount is not None else None,
            )
            if also:
                details.append(
                    "Also sends: "
                    + ", ".join(
                        f"#{x.number} {self._sup_name(x)} (ETB {money(x.total):,})" for x in also
                    )
                )
        if o.id in self.edited:
            raise Invalid(
                f"Confirm the change to order #{o.number} first. After that I'll show the new "
                "total for a separate approval."
            )
        params = {"order_id": o.id, "mode": mode, "version": o.version, "total": float(o.total)}
        self.decided.add(o.id)
        extra = ""
        if mode == "window":
            params["hours"] = int(hours or 8)
            extra = f" for {params['hours']} hours"
        if mode == "always":
            params["max_amount"] = float(_num(max_amount or o.total, "Amount"))
            extra = f" up to ETB {params['max_amount']:,.0f}"
        verb = "Deny" if mode == "deny" else "Approve"
        return self._make(
            "order_decision",
            params,
            f"{verb} order #{o.number} to {self._sup_name(o)} (ETB {money(o.total):,}): "
            f"{MODES[mode]}{extra}",
            details,
            f"/orders/{o.id}",
        )

    def edit_order_line(self, order_number, item_name: str, quantity) -> AgentAction:
        o = self.order(order_number)
        if o.status not in ("draft", "awaiting_approval", "approved"):
            raise Invalid(f"Order #{o.number} was already sent; it can't be edited.")
        if o.id in self.decided:
            raise Invalid(
                f"An approval for order #{o.number} is already waiting. Change the order first, "
                "then approve the new total separately."
            )
        it = self.item(item_name)
        line = next((x for x in o.lines if x.item_id == it.id), None)
        if not line:
            raise Invalid(f"Order #{o.number} has no {it.name}.")
        self.edited.add(o.id)
        q = qty(_num(quantity, "Quantity"))
        new_total = money(
            Decimal(o.total) + (q - Decimal(line.quantity)) * Decimal(line.unit_price)
        )
        return self._make(
            "edit_order_line",
            {"order_id": o.id, "line_id": line.id, "quantity": float(q)},
            f"Change {it.name} on order #{o.number} from {qty(line.quantity).normalize():f} to "
            f"{q.normalize():f} {it.unit}",
            [
                f"New order total: ETB {new_total:,}",
                "Any earlier approval is cancelled; the order is checked against your rules again.",
            ],
            f"/orders/{o.id}",
        )

    def extra_order(self, item_name: str, quantity, supplier_name: str = "") -> AgentAction:
        it = self.item(item_name)
        sup = (
            self.supplier(supplier_name)
            if supplier_name
            else (self.db.get(Supplier, it.preferred_supplier_id))
        )
        price = self.db.scalar(
            select(ItemSupplier).where(
                ItemSupplier.item_id == it.id, ItemSupplier.supplier_id == sup.id
            )
        )
        if not price:
            raise Invalid(f"{sup.name} doesn't sell {it.name}.")
        q = qty(_num(quantity, "Quantity"))
        if q <= 0:
            raise Invalid("Quantity must be more than zero.")
        total = money(q * Decimal(price.unit_price))
        return self._make(
            "extra_order",
            {"item_id": it.id, "supplier_id": sup.id, "quantity": float(q)},
            f"Order {q.normalize():f} {it.unit} {it.name} from {sup.name} (ETB {total:,})",
            [
                f"Price: ETB {money(price.unit_price):,} per {it.unit}",
                f"Delivery in {sup.lead_time_days} day(s)",
                "Your spending rules are checked when you confirm; if it's outside them it waits "
                "for your approval.",
            ],
            "/orders",
        )

    def rule_change(self, rule: str, value) -> AgentAction:
        if rule not in RULES:
            raise Invalid(f"Rule must be one of: {', '.join(RULES)}.")
        label, unit = RULES[rule]
        old = getattr(self.r, rule)

        def same(a, b) -> bool:
            if a is None or b is None or isinstance(a, bool) or isinstance(b, bool):
                return a == b
            return Decimal(str(a)) == Decimal(str(b))

        if rule == "auto_send_enabled":
            new = str(value).lower() in ("true", "on", "yes", "1")
            show = lambda v: "on" if v else "off"  # noqa: E731
        elif rule == "cash_budget" and value in (None, "", "none", "no limit", 0, "0"):
            new, show = None, (lambda v: "no limit" if v is None else f"ETB {money(v):,}")
        else:
            new = _num(value, label)
            show = (
                (lambda v: f"ETB {money(v):,}" if v is not None else "no limit")
                if unit == "ETB"
                else (lambda v: f"{Decimal(v).normalize():f}%")
            )
        if same(old, new):
            raise Invalid(f"{label} is already {show(old)}. Nothing to change.")
        return self._make(
            "change_rule",
            {
                "rule": rule,
                "value": None if new is None else (new if isinstance(new, bool) else float(new)),
            },
            f"{label}: {show(old)} → {show(new)}",
            ["Applies to the next checks and runs."],
            "/settings",
        )

    def supplier_approval(self, supplier_name: str, approved: bool) -> AgentAction:
        s = self.supplier(supplier_name)
        return self._make(
            "supplier_approval",
            {"supplier_id": s.id, "approved": bool(approved)},
            f"{'Add' if approved else 'Remove'} {s.name} {'to' if approved else 'from'} the "
            "approved suppliers",
            ["Orders to suppliers not on the list always ask you."],
            "/settings",
        )

    def supplier_add(
        self,
        name: str,
        email: str,
        delivery_days=1,
        items: list | None = None,
        approved: bool = True,
    ) -> AgentAction:
        name, email = " ".join(str(name).split()), str(email).strip().lower()
        if name.islower():
            name = name.title()
        if len(name) < 2:
            raise Invalid("What is the supplier's name?")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise Invalid("I need the supplier's email address to send them orders.")
        rows = self.db.scalars(select(Supplier).where(Supplier.restaurant_id == self.r.id))
        if any(x.name.lower() == name.lower() for x in rows):
            raise Invalid(f"{name} is already a supplier.")
        days = int(_num(delivery_days, "Delivery days"))
        prices, lines = [], []
        for entry in items or []:
            it = self.item(str(entry.get("item_name", "")))
            price = _num(entry.get("price"), f"The price of {it.name}")
            if price <= 0:
                raise Invalid(f"The price of {it.name} must be above 0.")
            prices.append({"item_id": it.id, "price": float(price)})
            lines.append(f"{it.name}: ETB {price:,.2f} per {it.unit}")
        return self._make(
            "supplier_add",
            {
                "name": name,
                "email": email,
                "lead_time_days": days,
                "approved": bool(approved),
                "prices": prices,
            },
            f"Add the supplier {name}",
            [
                f"Email: {email} · delivers in {days} day(s)",
                *(lines or ["No item prices yet: add them on the Suppliers page."]),
                "Approved for automatic orders."
                if approved
                else "Not approved yet: orders to them will ask you first.",
            ],
            "/suppliers",
        )

    def recipe_change(self, dish_name: str, item_name: str, quantity_per_portion) -> AgentAction:
        d, it = self.dish(dish_name), self.item(item_name)
        q = qty(_num(quantity_per_portion, "Quantity"))
        line = next((x for x in d.recipe if x.item_id == it.id), None)
        old = f"{qty(line.quantity).normalize():f} {it.unit}" if line else "not used"
        new = f"{q.normalize():f} {it.unit}" if q > 0 else "removed"
        return self._make(
            "recipe_change",
            {"menu_item_id": d.id, "item_id": it.id, "quantity": float(q)},
            f"Recipe {d.name}: {it.name} {old} → {new} per portion",
            ["Changes stock use from future sales imports, the forecast and dish costs."],
            "/sales",
        )

    def item_change(self, item_name: str, safety_stock=None, pack_size=None) -> AgentAction:
        it = self.item(item_name)
        params, parts = {"item_id": it.id}, []
        if safety_stock is not None:
            params["safety_stock"] = float(_num(safety_stock, "Safety stock"))
            parts.append(
                f"safety stock {qty(it.safety_stock).normalize():f} → "
                f"{Decimal(str(params['safety_stock'])).normalize():f} {it.unit}"
            )
        if pack_size is not None:
            p = _num(pack_size, "Pack size")
            if p <= 0:
                raise Invalid("Pack size must be more than zero.")
            params["pack_size"] = float(p)
            parts.append(
                f"pack size {qty(it.pack_size).normalize():f} → {p.normalize():f} {it.unit}"
            )
        if not parts:
            raise Invalid("Say what to change: safety stock or pack size.")
        return self._make(
            "item_change",
            params,
            f"{it.name}: " + ", ".join(parts),
            ["Used by the order formula from the next plan."],
            "/stock",
        )

    def price_change(self, item_name: str, agreed_price, supplier_name: str = "") -> AgentAction:
        it = self.item(item_name)
        sup = (
            self.supplier(supplier_name)
            if supplier_name
            else (self.db.get(Supplier, it.preferred_supplier_id))
        )
        p = self.db.scalar(
            select(ItemSupplier).where(
                ItemSupplier.item_id == it.id, ItemSupplier.supplier_id == sup.id
            )
        )
        if not p:
            raise Invalid(f"{sup.name} doesn't sell {it.name}.")
        new = money(_num(agreed_price, "Price"))
        if new == money(p.agreed_price):
            raise Invalid(f"The agreed price for {it.name} is already ETB {new:,}.")
        return self._make(
            "price_change",
            {"item_supplier_id": p.id, "price": float(new)},
            f"Agreed price for {it.name} from {sup.name}: ETB {money(p.agreed_price):,} → "
            f"ETB {new:,} per {it.unit}",
            ["Invoices are checked against the agreed price; dish costs update."],
            "/suppliers",
        )

    def menu_price(self, dish_name: str, price) -> AgentAction:
        dishes = list(self.db.scalars(select(MenuItem).where(MenuItem.restaurant_id == self.r.id)))
        dish = _best(dish_name, {d.name: d for d in dishes}, "dish")
        new = money(_num(price, "Price"))
        if new <= 0:
            raise Invalid("The price must be more than zero.")
        if new == money(dish.price):
            raise Invalid(f"{dish.name} is already ETB {new:,}.")
        return self._make(
            "menu_price",
            {"menu_item_id": dish.id, "price": float(new)},
            f"Menu price for {dish.name}: ETB {money(dish.price):,} → ETB {new:,}",
            ["The food-cost check on the Menu page uses the new price."],
            "/margins",
        )

    def send_credit_request(self, invoice_number: str) -> AgentAction:
        inv = self.invoice(invoice_number)
        c = self.db.scalar(select(CreditRequest).where(CreditRequest.invoice_id == inv.id))
        if not c:
            raise Invalid(f"Invoice {inv.invoice_number} has no credit request.")
        if c.status != "draft":
            raise Invalid(f"The credit request for {inv.invoice_number} was already sent.")
        sup = self.db.get(Supplier, inv.supplier_id)
        return self._make(
            "send_credit_request",
            {"invoice_id": inv.id},
            f"Email the credit request for ETB {money(c.amount):,} to {sup.name}",
            [
                f"Subject: {c.subject}",
                "It counts as disputed until the supplier issues the credit.",
            ],
            f"/invoices/{inv.id}",
        )

    def send_reminder(self, order_number) -> AgentAction:
        o = self.order(order_number)
        if o.status not in ("sent", "partly_received"):
            raise Invalid(f"Order #{o.number} is {o.status.replace('_', ' ')}; no reminder needed.")
        return self._make(
            "send_reminder",
            {"order_id": o.id},
            f"Email a delivery reminder for order #{o.number} to {self._sup_name(o)}",
            [f"Expected delivery: {o.expected_delivery:%A %d %B}"],
            f"/orders/{o.id}",
        )

    def stock_count(self, item_name: str, counted_quantity, correction: bool = False):
        from app.services.counts import unit_cost

        it = self.item(item_name)
        counted = qty(_num(counted_quantity, "Counted quantity"))
        today = local_today(self.r)
        # A second count of the same item today, with nothing moved since the first, is a
        # correction ("sorry, I meant 14"): it replaces the first instead of stacking on it.
        earlier = self.db.scalar(
            select(StockCount)
            .where(
                StockCount.item_id == it.id,
                StockCount.counted_on == today,
                StockCount.status != "replaced",
            )
            .order_by(StockCount.created_at.desc())
        )
        if earlier and not correction:
            moved = self.db.scalar(
                select(StockMovement.id).where(
                    StockMovement.item_id == it.id,
                    StockMovement.created_at > earlier.created_at,
                    StockMovement.source_id != earlier.id,
                )
            )
            if moved:
                earlier = None
        expected = qty(earlier.expected_quantity if earlier else it.on_hand)
        gap = counted - expected
        n = lambda d: f"{qty(d).normalize():f}"  # noqa: E731
        if earlier:
            title = (
                f"Replace today's {it.name} count of {n(earlier.counted_quantity)} {it.unit} "
                f"with {n(counted)} {it.unit}"
            )
        else:
            title = f"Count {it.name}: {n(counted)} {it.unit}"
        if gap < 0:
            value = money(-gap * unit_cost(self.db, it))
            result = (
                f"Expected {n(expected)} {it.unit}: {n(-gap)} {it.unit} missing (ETB {value:,})."
            )
        elif gap > 0:
            result = f"Expected {n(expected)} {it.unit}: {n(gap)} {it.unit} more than expected."
        else:
            result = f"Matches the expected {n(expected)} {it.unit}."
        return self._make(
            "stock_count",
            {
                "item_id": it.id,
                "counted": float(counted),
                "replaces": earlier.id if earlier else None,
            },
            title,
            [result, "Stock is set to the counted amount."],
            "/stock",
            manager_only=False,
        )

    def waste(self, item_name: str, quantity, reason: str = "waste", note: str = ""):
        it = self.item(item_name)
        amount = qty(_num(quantity, "Quantity"))
        if amount <= 0:
            raise Invalid("How much was thrown away?")
        if amount > qty(it.on_hand):
            raise Invalid(
                f"That's more than the {qty(it.on_hand).normalize():f} {it.unit} of {it.name} "
                "in stock. Count it first if the stock figure is wrong."
            )
        reason = reason if reason in ("waste", "staff_meal") else "waste"
        left = qty(it.on_hand) - amount
        return self._make(
            "waste",
            {"item_id": it.id, "quantity": float(amount), "reason": reason, "note": note[:200]},
            f"Record {amount.normalize():f} {it.unit} {it.name} as "
            f"{'staff meals' if reason == 'staff_meal' else 'waste'}",
            [f"Leaves {left.normalize():f} {it.unit} in stock."],
            "/stock",
            manager_only=False,
        )

    def record_delivery(
        self, order_number=None, supplier_name: str = "", items=None, note: str = ""
    ) -> AgentAction:
        """What arrived on a delivery. Items not mentioned are taken as arrived in full; the card
        lists every line, so the person sees and confirms each amount."""
        if order_number:
            o = self.order(order_number)
        else:
            if not supplier_name:
                raise Invalid("Which delivery: which supplier or order number?")
            sup = self.supplier(supplier_name)
            open_ = list(
                self.db.scalars(
                    select(PurchaseOrder).where(
                        PurchaseOrder.restaurant_id == self.r.id,
                        PurchaseOrder.supplier_id == sup.id,
                        PurchaseOrder.status == "sent",
                    )
                )
            )
            if not open_:
                raise Invalid(f"No order from {sup.name} is waiting for a delivery.")
            if len(open_) > 1:
                nums = ", ".join(f"#{x.number}" for x in open_)
                raise Invalid(f"{sup.name} has several deliveries due ({nums}). Which order?")
            o = open_[0]
        if o.status != "sent":
            state = o.status.replace("_", " ")
            raise Invalid(f"Order #{o.number} is {state}; its delivery can't be recorded now.")
        said = {}
        for entry in items or []:
            it = self.item(str(entry.get("item_name", "")))
            said[it.id] = qty(_num(entry.get("quantity"), f"{it.name} amount"))
        lines, details, short = {}, [], False
        for line in o.lines:
            it = self.db.get(Item, line.item_id)
            got = said.pop(it.id, qty(line.quantity))
            if got < 0:
                raise Invalid(f"{it.name}: the amount can't be negative.")
            lines[line.id] = float(got)
            n = lambda d: f"{qty(d).normalize():f}"  # noqa: E731
            if got == qty(line.quantity):
                details.append(f"{it.name}: {n(got)} {it.unit} (as ordered)")
            else:
                short = short or got < qty(line.quantity)
                details.append(f"{it.name}: {n(got)} of {n(line.quantity)} {it.unit}")
        if said:
            names = ", ".join(self.db.get(Item, i).name for i in said)
            raise Invalid(f"{names} isn't on order #{o.number}.")
        if short:
            details.append("A short-delivery note to the supplier will be drafted for the manager.")
        return self._make(
            "record_delivery",
            {"order_id": o.id, "lines": lines, "note": note[:200]},
            f"Record the delivery for order #{o.number} from {self._sup_name(o)}",
            details,
            f"/orders/{o.id}",
            manager_only=False,
        )

    def shortage_notice(self, order_number) -> AgentAction:
        from app.services import orders

        o = self.order(order_number)
        lines = orders.shortage_lines(self.db, o)
        if not lines:
            if o.status in ("sent", "approved"):
                raise Invalid(
                    f"Order #{o.number}'s delivery hasn't been recorded yet. Record what arrived "
                    "on the order's page first."
                )
            raise Invalid(f"Nothing was missing from order #{o.number}.")
        note = self.db.scalar(
            select(OutboundEmail).where(
                OutboundEmail.order_id == o.id, OutboundEmail.kind == "shortage"
            )
        )
        if note and note.status == "sent":
            raise Invalid(f"{self._sup_name(o)} was already told about this shortage.")
        if note and note.status == "withdrawn":
            raise Invalid(f"No note needed: {note.error}")
        return self._make(
            "shortage_notice",
            {"order_id": o.id},
            f"Tell {self._sup_name(o)} what was missing from order #{o.number}",
            [
                *(
                    f"{x['item']}: {x['received'].normalize():f} of {x['ordered'].normalize():f} "
                    f"{x['unit']} received, {x['missing'].normalize():f} missing "
                    f"(ETB {x['value']:,})"
                    for x in lines
                ),
                "Asks them to deliver the rest or invoice only what arrived.",
            ],
            f"/orders/{o.id}",
        )

    def resolve_gap(self, item_name: str, reason: str) -> AgentAction:
        it = self.item(item_name)
        if reason not in REASONS:
            raise Invalid(f"Reason must be one of: {', '.join(REASONS)}.")
        c = self.db.scalar(
            select(StockCount)
            .where(StockCount.item_id == it.id, StockCount.status == "open")
            .order_by(StockCount.created_at.desc())
        )
        if not c:
            raise Invalid(f"There's no open stock gap for {it.name}.")
        return self._make(
            "resolve_gap",
            {"count_id": c.id, "reason": reason},
            f"Explain the {it.name} gap (ETB {abs(money(c.gap_value)):,}): {REASONS[reason]}",
            [],
            "/stock",
        )

    def run_planning(self) -> AgentAction:
        return self._make(
            "run_planning",
            {},
            "Run the morning purchasing plan now",
            [
                "Orders within your rules are emailed to suppliers; the rest wait for you.",
                "You get the summary email.",
            ],
            "/orders",
        )


def describe(a: AgentAction) -> dict:
    return {
        "id": a.id,
        "kind": a.kind,
        "title": a.title,
        "details": a.details,
        "status": a.status,
        "result": a.result,
        "link": a.link,
        "manager_only": a.manager_only,
        "created_at": a.created_at,
    }


__all__ = ["OrderLine", "Proposals", "Invalid", "describe", "RULES", "MODES"]
