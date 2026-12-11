"""Budget-limited ordering: when cash is short, keep what runs out first, trim, postpone.

Priority: whole days of stock left (fewer first), then the daily sales of the dishes that
need the item (more first).
Each item either keeps its full order, is cut to the minimum (no safety buffer), or is
postponed, and the reason is recorded. Plain arithmetic, no AI."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MenuItem, Sale
from app.services.common import money, qty, round_up_to_pack
from app.services.forecast import PlanLine


def days_left(p: PlanLine) -> Decimal:
    if p.daily <= 0:
        return Decimal(999)
    return (p.on_hand + p.on_order_in_time) / p.daily


def sales_per_day(db: Session, restaurant_id: str, today: date) -> dict[str, Decimal]:
    """{item_id: ETB of dish sales per day that need this item} over the last 28 days."""
    since = today - timedelta(days=28)
    out: dict[str, Decimal] = defaultdict(Decimal)
    for sale in db.scalars(
        select(Sale).where(Sale.restaurant_id == restaurant_id, Sale.sold_on >= since)
    ):
        dish = db.get(MenuItem, sale.menu_item_id)
        for line in dish.recipe:
            out[line.item_id] += Decimal(sale.quantity) * Decimal(dish.price) / 28
    return out


def apply(
    lines: list[PlanLine], budget: Decimal, importance: dict[str, Decimal] | None = None
) -> tuple[list[PlanLine], list[dict]]:
    """Returns (lines to order, decisions for every item that was cut or postponed)."""
    importance = importance or {}
    remaining = Decimal(budget)
    kept, notes = [], []

    def priority(p: PlanLine):
        return (int(days_left(p)), -importance.get(p.item.id, Decimal(0)))

    for p in sorted(lines, key=priority):
        full = money(p.order_quantity * p.unit_price)
        cover = days_left(p).quantize(Decimal("0.1"))
        if full <= remaining:
            kept.append(p)
            remaining -= full
            continue
        # Buy what fits, up to the minimum that lasts until the next delivery (no buffer).
        pack = Decimal(p.item.pack_size) or Decimal(1)
        minimum = round_up_to_pack(max(Decimal(0), p.shortfall - p.safety), pack)
        pack_cost = pack * p.unit_price
        affordable = (remaining // pack_cost) * pack if pack_cost > 0 else Decimal(0)
        buy = qty(min(minimum, affordable, p.order_quantity))
        if buy > 0:
            notes.append(
                {
                    "item": p.item.name,
                    "action": "reduced",
                    "from": float(p.order_quantity),
                    "to": float(buy),
                    "unit": p.item.unit,
                    "why": f"{cover} days of stock left; bought {buy.normalize():f} of "
                    f"{qty(p.order_quantity).normalize():f} {p.item.unit} to fit "
                    f"the budget (no safety buffer)",
                }
            )
            p.order_quantity = buy
            kept.append(p)
            remaining -= money(buy * p.unit_price)
        else:
            notes.append(
                {
                    "item": p.item.name,
                    "action": "postponed",
                    "from": float(p.order_quantity),
                    "to": 0.0,
                    "unit": p.item.unit,
                    "why": f"{cover} days of stock left; fewer sales depend on it and "
                    f"ETB {full:,.0f} doesn't fit the ETB {remaining:,.0f} left",
                }
            )
    return kept, notes
