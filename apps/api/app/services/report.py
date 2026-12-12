"""Weekly owner report: what the agent protected, found and cost. Sent on Mondays."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AgentRun,
    CreditRequest,
    GoodsReceipt,
    Invoice,
    Item,
    PurchaseOrder,
    Restaurant,
    StockCount,
    Supplier,
)
from app.services import mailer
from app.services.common import local_today, log, money


def build(db: Session, restaurant: Restaurant, end: date | None = None) -> dict:
    end = end or local_today(restaurant)
    start = end - timedelta(days=6)  # 7 days including today
    rid = restaurant.id

    def in_week(d) -> bool:
        return d is not None and start <= (d.date() if hasattr(d, "date") else d) <= end

    credits = [
        c
        for c in db.scalars(select(CreditRequest).join(Invoice).where(Invoice.restaurant_id == rid))
        if in_week(c.created_at) or in_week(c.updated_at)
    ]
    # found and not yet recovered (drafted or sent), so the owner sees it before it's sent
    disputed = sum(
        (Decimal(c.amount) for c in credits if c.status in ("draft", "sent")), Decimal(0)
    )
    recovered = sum((Decimal(c.amount) for c in credits if c.status == "credited"), Decimal(0))
    gaps = [
        g
        for g in db.scalars(select(StockCount).join(Item).where(Item.restaurant_id == rid))
        if in_week(g.counted_on) and g.gap_quantity < 0
    ]
    gap_open = sum((abs(Decimal(g.gap_value)) for g in gaps if g.status == "open"), Decimal(0))
    gap_explained = sum((abs(Decimal(g.gap_value)) for g in gaps if g.status != "open"), Decimal(0))

    orders = [
        o
        for o in db.scalars(select(PurchaseOrder).where(PurchaseOrder.restaurant_id == rid))
        if in_week(o.order_date)
    ]
    sent = [o for o in orders if o.sent_at]
    auto = [o for o in sent if (o.policy_result or {}).get("decision") == "policy"]
    spend = sum((Decimal(o.total) for o in sent), Decimal(0))

    suppliers = defaultdict(lambda: {"deliveries": 0, "complete_on_time": 0, "disputes": 0})
    for o in db.scalars(select(PurchaseOrder).where(PurchaseOrder.restaurant_id == rid)):
        receipt = db.scalar(select(GoodsReceipt).where(GoodsReceipt.order_id == o.id))
        if not receipt or not in_week(receipt.received_on):
            continue
        name = db.get(Supplier, o.supplier_id).name
        s = suppliers[name]
        s["deliveries"] += 1
        complete = all(Decimal(x.received_quantity or 0) >= Decimal(x.quantity) for x in o.lines)
        on_time = o.expected_delivery is None or receipt.received_on <= o.expected_delivery
        s["complete_on_time"] += int(complete and on_time)
        inv = db.scalar(select(Invoice).where(Invoice.order_id == o.id))
        s["disputes"] += int(bool(inv and inv.disputed_total > 0))
    reliability = [
        {"supplier": k, **v, "score": round(100 * v["complete_on_time"] / v["deliveries"])}
        for k, v in sorted(suppliers.items())
    ]

    runs = [
        r
        for r in db.scalars(select(AgentRun).where(AgentRun.restaurant_id == rid))
        if in_week(r.created_at)
    ]
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "restaurant": restaurant.name,
        "money": {
            "disputed": float(money(disputed)),
            "recovered": float(money(recovered)),
            "stock_gaps_open": float(money(gap_open)),
            "stock_gaps_explained": float(money(gap_explained)),
            "spend": float(money(spend)),
        },
        "orders": {
            "sent": len(sent),
            "automatic": len(auto),
            "approved": len(sent) - len(auto),
            "denied": sum(1 for o in orders if o.status == "rejected"),
            "emergency": sum(1 for o in orders if o.is_emergency),
        },
        "suppliers": reliability,
        "ai": {"runs": len(runs), "tokens": sum(r.input_tokens + r.output_tokens for r in runs)},
    }


def to_text(r: dict) -> str:
    m, o = r["money"], r["orders"]
    lines = [
        f"Weekly purchasing report for {r['restaurant']} ({r['start']} to {r['end']})",
        "",
        "Money",
        f"- Overcharges disputed with suppliers: ETB {m['disputed']:,.0f}",
        f"- Credits received (recovered): ETB {m['recovered']:,.0f}",
        f"- Unexplained stock gaps: ETB {m['stock_gaps_open']:,.0f} "
        f"(explained: ETB {m['stock_gaps_explained']:,.0f})",
        f"- Spent on orders: ETB {m['spend']:,.0f}",
        "",
        "Orders",
        f"- {o['sent']} sent: {o['automatic']} automatically within your rules, "
        f"{o['approved']} after your approval; {o['denied']} denied",
        f"- Emergency orders to prevent running out: {o['emergency']}",
        "",
        "Suppliers (deliveries complete and on time)",
    ]
    lines += [
        f"- {s['supplier']}: {s['complete_on_time']} of {s['deliveries']} ({s['score']}%)"
        + (f", {s['disputes']} invoice dispute(s)" if s["disputes"] else "")
        for s in r["suppliers"]
    ] or ["- No deliveries this week"]
    lines += ["", f"Agent: {r['ai']['runs']} runs, {r['ai']['tokens']:,} AI tokens."]
    return "\n".join(lines)


def send(db: Session, restaurant: Restaurant, key: str) -> dict:
    r = build(db, restaurant)
    email = mailer.draft(
        db,
        restaurant,
        key,
        "weekly_report",
        restaurant.manager_email,
        f"Weekly purchasing report: ETB {r['money']['disputed']:,.0f} disputed, "
        f"{r['orders']['sent']} orders",
        to_text(r),
    )
    mailer.send(db, restaurant, email)
    log(db, restaurant.id, "agent", "weekly_report", "Weekly owner report emailed.")
    return r
