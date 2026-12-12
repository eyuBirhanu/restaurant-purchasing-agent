"""Scheduled runs: 07:00 planning and 15:00 late-delivery check. Safe to call twice."""

import re
import time
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AgentRun, PurchaseOrder, Restaurant, Supplier
from app.services import budget, counts, forecast, mailer, orders, report
from app.services.common import local_today, log, money
from app.services.external import Signals, live_signals
from app.services.google import now


def _start(db: Session, restaurant: Restaurant, trigger: str, run_key: str) -> AgentRun | None:
    if db.scalar(select(AgentRun).where(AgentRun.run_key == run_key)):
        return None
    run = AgentRun(restaurant_id=restaurant.id, trigger=trigger, run_key=run_key, steps=[])
    db.add(run)
    try:
        db.commit()  # saved first: a second run at the same moment stops here, not mid-way
    except IntegrityError:
        db.rollback()
        return None
    return run


def _step(run: AgentRun, name: str, result: str, **extra) -> None:
    run.steps = [*run.steps, {"step": len(run.steps) + 1, "name": name, "result": result, **extra}]


def morning_run(
    db: Session,
    restaurant: Restaurant,
    signals: Signals | None = None,
    force_key: str | None = None,
) -> AgentRun:
    started = time.perf_counter()
    today = local_today(restaurant)
    run_key = force_key or f"morning:{restaurant.id}:{today.isoformat()}"
    run = _start(db, restaurant, "morning_check", run_key)
    if run is None:
        return db.scalar(select(AgentRun).where(AgentRun.run_key == run_key))
    # A new plan replaces the previous plan's undecided orders, so each need has one decision.
    stale = list(
        db.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == restaurant.id,
                PurchaseOrder.status.in_(("draft", "awaiting_approval")),
                PurchaseOrder.run_key.like("morning:%"),
                PurchaseOrder.run_key != run_key,
                PurchaseOrder.is_emergency.is_(False),
            )
        )
    )
    for old in stale:
        old.status = "superseded"
        log(
            db,
            restaurant.id,
            "agent",
            "order_superseded",
            f"Order #{old.number} was replaced by the new plan; it was never sent.",
            run_id=run.id,
            order_id=old.id,
        )
    if stale:
        _step(
            run,
            "replace_old_plan",
            "Replaced undecided orders from the earlier plan: "
            + ", ".join(f"#{o.number}" for o in stale)
            + ".",
        )
    if signals is None:
        signals = live_signals(restaurant, today, today + timedelta(days=7))
    holidays = {d: n for d, n in signals.holidays.items() if today < d <= today + timedelta(days=7)}
    _step(
        run,
        "load_signals",
        "Holidays: "
        + (
            ", ".join(f"{n} ({d:%a %d %b})" for d, n in holidays.items())
            or "none in the next 7 days"
        )
        + ". "
        + " ".join(signals.notes),
        tool="nager.date + open-meteo",
    )
    plan = forecast.build_plan(db, restaurant, today, signals)
    needed = [p for p in plan if p.order_quantity > 0]
    _step(
        run,
        "forecast_and_calculate",
        f"Checked {len(plan)} items; {len(needed)} need ordering.",
        tool="forecast (code)",
    )

    cuts: list[dict] = []
    if restaurant.cash_budget is not None and needed:
        total = sum((p.order_quantity * p.unit_price for p in needed), Decimal(0))
        if total > Decimal(restaurant.cash_budget):
            kept, cuts = budget.apply(
                needed,
                Decimal(restaurant.cash_budget),
                budget.sales_per_day(db, restaurant.id, today),
            )
            plan = kept
            _step(
                run,
                "budget",
                f"Orders would cost ETB {money(total):,}, above the ETB "
                f"{money(restaurant.cash_budget):,} cash available. Kept the items that run "
                f"out first; " + "; ".join(f"{c['item']} {c['action']}" for c in cuts) + ".",
                tool="budget (code)",
                cuts=cuts,
            )
    sent, held, failed = [], [], []
    for supplier_id, lines in forecast.plan_by_supplier(plan).items():
        supplier = db.get(Supplier, supplier_id)
        names = ", ".join(
            f"{p.item.name} {p.order_quantity.normalize():f} {p.item.unit}" for p in lines
        )
        order = orders.create_draft(
            db,
            restaurant,
            supplier,
            lines,
            today,
            key=f"{run_key}:{supplier_id}",
            run_key=run_key,
            reason=f"Stock will run short before the next delivery: {names}.",
        )
        decision = orders.try_send(db, restaurant, order, "agent", run_id=run.id)
        db.commit()  # each supplier's email is saved as sent before the next one goes out
        if order.status == "sent":
            sent.append(order)
        elif order.status == "awaiting_approval":
            held.append((order, decision.detail))
        else:
            failed.append(order)
        _step(
            run,
            "policy_check_and_send",
            f"Order #{order.number} to {supplier.name} (ETB {money(order.total):,}): "
            f"{order.status.replace('_', ' ')}. {decision.detail}",
            tool="policy engine",
        )

    def n(count: int, word: str) -> str:
        return f"{count} {word}{'' if count == 1 else 's'}"

    lines = [f"Good morning. Here is today's purchasing run for {restaurant.name}."]
    if held:
        lines.append(
            f"{n(len(held), 'order')} {'is' if len(held) == 1 else 'are'} waiting for you: "
            "tap Review to approve or deny."
        )
    lines.append("")
    if sent:
        lines.append(f"Sent to suppliers ({len(sent)})")
        lines += [
            f"- Order #{o.number} to {db.get(Supplier, o.supplier_id).name}, ETB {money(o.total):,}"
            for o in sent
        ]
        lines.append("")
    if held:
        lines.append(f"Needs your decision ({len(held)})")
        for o, why in held:
            lines.append(
                f"- Order #{o.number} to {db.get(Supplier, o.supplier_id).name}, "
                f"ETB {money(o.total):,}"
            )
            # one reason per line, so the owner sees at a glance what stopped it
            for reason in re.split(r"(?<=\.)\s+(?=[A-Z])", why.strip()):
                lines.append(f"  · {reason}")
            lines.append(f"  Review: {orders.approval_link(db, o)}")
        lines.append("")
    if failed:
        lines.append(f"Approved but not emailed ({len(failed)}): check Google in Settings.")
    if cuts:
        lines.append(f"Cash available today is ETB {money(restaurant.cash_budget):,}, so:")
        lines += [f"- {c['item']}: {c['action']} ({c['why']})" for c in cuts]
        lines.append("")
    if not (sent or held or failed):
        lines.append("Stock is sufficient. No orders needed today.")
    to_count = counts.suggested(db, restaurant)
    if to_count:
        lines.append(
            "Please count today (most value at risk): "
            + ", ".join(c["item"] for c in to_count)
            + "."
        )
        lines.append("")
    lines.append("Opening a review link never approves anything; you confirm in the app.")
    subject = (
        f"{n(len(sent), 'order')} sent, {len(held)} need{'s' if len(held) == 1 else ''} you"
        if (sent or held)
        else "No orders needed today"
    )
    summary = mailer.draft(
        db,
        restaurant,
        f"summary:{run_key}",
        "summary",
        restaurant.manager_email,
        f"Purchasing: {subject}",
        "\n".join(lines),
    )
    try:
        mailer.send(db, restaurant, summary)
        _step(run, "email_summary", f"Summary emailed to the manager: {subject}.", tool="gmail")
    except mailer.MailError as exc:
        _step(run, "email_summary", f"Summary not emailed: {exc}", tool="gmail")

    if today.weekday() == 0 and not force_key:  # Monday: weekly owner report
        try:
            report.send(db, restaurant, f"weekly:{restaurant.id}:{today.isoformat()}")
            _step(run, "weekly_report", "Weekly owner report emailed.", tool="gmail")
        except mailer.MailError as exc:
            _step(run, "weekly_report", f"Weekly report not emailed: {exc}", tool="gmail")
    run.status, run.reply_text = "ok", subject
    run.finished_at = now()
    run.duration_ms = int((time.perf_counter() - started) * 1000)
    log(db, restaurant.id, "agent", "morning_run", f"Morning run: {subject}.", run_id=run.id)
    db.commit()
    return run


def followup_run(db: Session, restaurant: Restaurant, force_key: str | None = None) -> AgentRun:
    started = time.perf_counter()
    today = local_today(restaurant)
    run_key = force_key or f"followup:{restaurant.id}:{today.isoformat()}"
    run = _start(db, restaurant, "delivery_followup", run_key)
    if run is None:
        return db.scalar(select(AgentRun).where(AgentRun.run_key == run_key))
    late = list(
        db.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == restaurant.id,
                PurchaseOrder.status == "sent",
                PurchaseOrder.expected_delivery <= today,
            )
        )
    )
    for order in late:
        supplier = db.get(Supplier, order.supplier_id)
        days = (today - order.expected_delivery).days
        when = "today" if days == 0 else f"{days} day(s) ago"
        mailer.draft(
            db,
            restaurant,
            f"reminder:{order.id}:{today.isoformat()}",
            "reminder",
            supplier.email,
            f"Delivery reminder: order #{order.number}",
            f"Hello {supplier.contact_name or supplier.name},\n\nOrder #{order.number} was due "
            f"{when} ({order.expected_delivery:%d %B}) and hasn't arrived yet. Could you confirm "
            f"when it will be delivered?\n\nThank you,\n{restaurant.name}",
            order_id=order.id,
        )
        log(
            db,
            restaurant.id,
            "agent",
            "delivery_late",
            f"Order #{order.number} from {supplier.name} was due {when} and hasn't been "
            "received. A reminder email is ready for your approval.",
            status="warning",
            run_id=run.id,
            order_id=order.id,
        )
    _step(
        run,
        "check_deliveries",
        f"{len(late)} late deliveries; reminders drafted for approval."
        if late
        else "All deliveries due so far have arrived.",
        tool="orders (code)",
    )
    run.status, run.reply_text = (
        "ok",
        f"{len(late)} late {'delivery' if len(late) == 1 else 'deliveries'}"
        if late
        else "all deliveries on time",
    )
    run.finished_at = now()
    run.duration_ms = int((time.perf_counter() - started) * 1000)
    db.commit()
    return run
