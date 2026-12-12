"""Runs an action the agent proposed, after a person confirms it. Each action calls the same
route function the screens use, so the same roles, rules and permission checks apply."""

import logging
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Current
from app.core.errors import AppError
from app.models import (
    AgentAction,
    Item,
    ItemSupplier,
    OutboundEmail,
    PurchaseOrder,
    Supplier,
)
from app.services import mailer, orders
from app.services.common import local_today, money, qty
from app.services.forecast import PlanLine
from app.services.google import now

logger = logging.getLogger(__name__)


def confirm(db: Session, ctx: Current, action: AgentAction) -> AgentAction:
    if action.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Action not found.")
    if action.status != "pending":
        raise AppError(409, "already_decided", f"This action is already {action.status}.")
    if action.manager_only and ctx.user.role != "manager":
        raise AppError(403, "forbidden", "Only the owner or manager can confirm this.")
    if action.created_at and action.created_at.replace(tzinfo=now().tzinfo) < now() - timedelta(
        hours=12
    ):
        raise AppError(410, "expired", "This proposal is older than 12 hours. Ask again.")
    try:
        result = _run(db, ctx, action)
        action.status, action.result = "done", result
    except AppError as exc:
        db.rollback()
        action = db.get(AgentAction, action.id)
        action.status, action.result = "failed", exc.message
    except Exception:  # noqa: BLE001 - nothing half-done is kept; the card says it failed
        logger.exception("confirming action %s failed", action.id)
        db.rollback()
        action = db.get(AgentAction, action.id)
        action.status, action.result = "failed", "Something went wrong. Nothing was changed."
    action.decided_by, action.decided_at = ctx.user.email, now()
    db.commit()
    return action


def cancel(db: Session, ctx: Current, action: AgentAction) -> AgentAction:
    if action.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Action not found.")
    if action.status != "pending":
        raise AppError(409, "already_decided", f"This action is already {action.status}.")
    if action.manager_only and ctx.user.role != "manager":
        raise AppError(403, "forbidden", "Only the owner or manager can cancel this.")
    action.status, action.decided_by, action.decided_at = "cancelled", ctx.user.email, now()
    db.commit()
    return action


def _run(db: Session, ctx: Current, a: AgentAction) -> str:
    from app.api.routes import control
    from app.api.routes import inventory as inv_routes
    from app.api.routes import orders as order_routes

    p, r = a.params, ctx.restaurant
    match a.kind:
        case "order_decision":
            body = order_routes.DecisionBody(
                mode=p["mode"],
                hours=p.get("hours"),
                max_amount=p.get("max_amount"),
                expected_version=p.get("version"),  # the order the card showed, or nothing
            )
            out = order_routes.order_decision(p["order_id"], body, ctx, db)
            o = out["order"]
            sent = out.get("sent") or []
            if o["status"] == "rejected":
                return f"Order #{o['number']} denied."
            if o["status"] == "sent":
                more = [n for n in sent if n != o["number"]]
                return f"Order #{o['number']} approved and emailed to {o['supplier']['name']}." + (
                    f" Also sent: #{', #'.join(map(str, more))}." if more else ""
                )
            return f"Order #{o['number']} is approved but not emailed: {o['last_error']}"
        case "edit_order_line":
            body = order_routes.LineEdit(line_id=p["line_id"], quantity=Decimal(str(p["quantity"])))
            o = order_routes.edit_line(p["order_id"], body, ctx, db)
            return (
                f"Order #{o['number']} updated (ETB {o['total']:,.0f}). It needs approval again."
                if o["status"] == "awaiting_approval"
                else f"Order #{o['number']} updated (ETB {o['total']:,.0f})."
            )
        case "extra_order":
            item, sup = db.get(Item, p["item_id"]), db.get(Supplier, p["supplier_id"])
            price = db.scalar(
                select(ItemSupplier).where(
                    ItemSupplier.item_id == item.id, ItemSupplier.supplier_id == sup.id
                )
            )
            if price is None:
                raise AppError(
                    422, "no_price", f"{sup.name} doesn't sell {item.name}. Nothing was ordered."
                )
            q = qty(p["quantity"])
            line = PlanLine(
                item=item,
                supplier=sup,
                unit_price=money(price.unit_price),
                agreed_price=money(price.agreed_price),
                lead_days=sup.lead_time_days,
                review_days=0,
                need=q,
                daily=Decimal(0),
                safety=Decimal(0),
                on_hand=qty(item.on_hand),
                on_order_in_time=Decimal(0),
                on_order_late=Decimal(0),
                shortfall=q,
                order_quantity=q,
            )
            o = orders.create_draft(
                db,
                r,
                sup,
                [line],
                local_today(r),
                key=f"chat:{a.id}",
                run_key=None,
                reason=f"Requested in chat by {ctx.user.name}.",
            )
            for x in o.lines:
                x.calculation = x.calculation | {
                    "text": f"Requested in chat: {q.normalize():f} {item.unit}"
                }
            decision = orders.try_send(db, r, o, "manager")
            db.commit()
            a.link = f"/orders/{o.id}"
            if o.status == "sent":
                return f"Order #{o.number} emailed to {sup.name} (ETB {money(o.total):,})."
            if o.status == "awaiting_approval":
                return (
                    f"Order #{o.number} created but held by your rules: {decision.detail} "
                    "Approve it if you still want it."
                )
            return f"Order #{o.number} created; not emailed: {o.last_error}"
        case "change_rule":
            current = control._policies(r)
            current[p["rule"]] = p["value"]
            control.put_policies(control.Policies(**current), ctx, db)
            return "Rule updated."
        case "supplier_approval":
            control.approve_supplier(
                p["supplier_id"], control.SupplierApproval(approved=p["approved"]), ctx, db
            )
            return "Approved suppliers updated."
        case "supplier_add":
            sup = inv_routes.add_supplier(inv_routes.NewSupplier(**p), ctx, db)
            a.link = "/suppliers"
            return f"{sup['name']} added as a supplier."
        case "recipe_change":
            inv_routes.edit_recipe(
                p["menu_item_id"],
                inv_routes.RecipeEdit(item_id=p["item_id"], quantity=Decimal(str(p["quantity"]))),
                ctx,
                db,
            )
            return "Recipe updated."
        case "item_change":
            inv_routes.edit_item(
                p["item_id"],
                inv_routes.ItemEdit(
                    safety_stock=p.get("safety_stock"), pack_size=p.get("pack_size")
                ),
                ctx,
                db,
            )
            return "Item updated."
        case "price_change":
            price = db.get(ItemSupplier, p["item_supplier_id"])
            inv_routes.edit_price(
                price.supplier_id,
                price.item_id,
                inv_routes.PriceEdit(agreed_price=Decimal(str(p["price"]))),
                ctx,
                db,
            )
            return "Agreed price updated."
        case "send_credit_request":
            order_routes.send_credit(p["invoice_id"], ctx, db)
            return "Credit request emailed. It counts as disputed until the supplier credits it."
        case "menu_price":
            out = inv_routes.edit_dish(
                p["menu_item_id"], inv_routes.DishEdit(price=Decimal(str(p["price"]))), ctx, db
            )
            return f"Menu price saved: ETB {Decimal(str(p['price'])):,.0f}."
        case "record_delivery":
            body = order_routes.ReceiptBody(
                lines={k: Decimal(str(v)) for k, v in p["lines"].items()},
                note=p.get("note") or None,
            )
            out = order_routes.receive(p["order_id"], body, ctx, db)
            short = out.get("shortage") or []
            return f"Delivery recorded for order #{out['number']}" + (
                "; a short-delivery note is ready for the manager." if short else "; stock updated."
            )
        case "stock_count":
            from app.models import StockCount
            from app.services import counts

            item = db.get(Item, p["item_id"])
            counted = qty(p["counted"])
            earlier = db.get(StockCount, p["replaces"]) if p.get("replaces") else None
            if earlier and earlier.status != "replaced":
                c = counts.replace_count(db, r, earlier, counted, ctx.user.email)
            else:
                c = counts.record_count(db, r, item, counted, ctx.user.email)
            db.commit()
            gap = Decimal(c.gap_quantity)
            return f"{item.name} counted: {counted.normalize():f} {item.unit}" + (
                f", {abs(gap).normalize():f} {item.unit} below expected (ETB {abs(c.gap_value):,})."
                if gap < 0
                else "."
            )
        case "waste":
            item = db.get(Item, p["item_id"])
            out = inv_routes.record_waste(
                inv_routes.WasteBody(
                    item_id=item.id,
                    quantity=Decimal(str(p["quantity"])),
                    reason=p["reason"],
                    note=p.get("note") or None,
                ),
                ctx,
                db,
            )
            return f"Recorded. {item.name} now {out['on_hand']:g} {item.unit}."
        case "shortage_notice":
            o = db.get(PurchaseOrder, p["order_id"])
            email = orders.shortage_notice(db, r, o)
            db.commit()
            control.approve_email(email.id, ctx, db)
            a.link = f"/orders/{o.id}"
            return f"Short-delivery note emailed to {db.get(Supplier, o.supplier_id).name}."
        case "send_reminder":
            o = db.get(PurchaseOrder, p["order_id"])
            email = db.scalar(
                select(OutboundEmail).where(
                    OutboundEmail.order_id == o.id,
                    OutboundEmail.kind == "reminder",
                    OutboundEmail.status != "sent",
                )
            )
            if email is None:
                sup = db.get(Supplier, o.supplier_id)
                email = mailer.draft(
                    db,
                    r,
                    f"reminder:{o.id}:chat:{a.id}",
                    "reminder",
                    sup.email,
                    f"Delivery reminder: order #{o.number}",
                    f"Hello {sup.contact_name or sup.name},\n\nCould you confirm when order "
                    f"#{o.number} (due {o.expected_delivery:%d %B}) will be delivered?\n\n"
                    f"Thank you,\n{r.name}",
                    order_id=o.id,
                )
                db.commit()
            control.approve_email(email.id, ctx, db)
            return "Reminder emailed."
        case "resolve_gap":
            inv_routes.resolve_count(
                p["count_id"], inv_routes.ResolveBody(reason=p["reason"]), ctx, db
            )
            return "Gap explained."
        case "run_planning":
            run = control.run_morning_now(ctx, db)
            return f"Done: {run['reply']}."
    raise AppError(422, "unknown_action", "Unknown action.")
