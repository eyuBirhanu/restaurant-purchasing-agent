"""Demand forecast and order quantities. Plain arithmetic, fully tested; no AI here.

Forecast for a day = average use on that weekday over the last 4 weeks
                     × recent trend (last 7 days vs the 7 before, limited to ±20%)
                     × (1 + holiday uplift) if it's a public holiday
                     × (1 + rain adjustment) if rain is likely (≥ 60%).
Order quantity Q = max(0, need over (lead time + review period) + safety − on hand
                         − on order arriving in time), rounded up to the pack size.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item, ItemSupplier, OrderLine, PurchaseOrder, Restaurant, Sale, Supplier
from app.services.common import money, qty, round_up_to_pack
from app.services.external import Signals
from app.services.sales_import import usage_for_sales

HISTORY_DAYS = 28
TREND_LIMIT = Decimal("0.20")
RAIN_THRESHOLD = 60
# Only orders the supplier actually received count as incoming. An approved order that failed
# to send, or one still awaiting a decision, is not stock on its way.
OPEN_STATUSES = ("sent", "partly_received")


def daily_usage(db: Session, restaurant_id: str, today: date) -> dict[str, dict[date, Decimal]]:
    start = today - timedelta(days=HISTORY_DAYS)
    sales = list(
        db.scalars(
            select(Sale).where(
                Sale.restaurant_id == restaurant_id, Sale.sold_on >= start, Sale.sold_on < today
            )
        )
    )
    return usage_for_sales(db, sales)


@dataclass
class DayForecast:
    day: date
    base: Decimal
    trend: Decimal
    holiday: str | None
    rain: int | None
    quantity: Decimal


def forecast_item(
    usage: dict[date, Decimal],
    today: date,
    days: list[date],
    restaurant: Restaurant,
    signals: Signals,
) -> tuple[list[DayForecast], Decimal]:
    last7 = sum((usage.get(today - timedelta(days=d), Decimal(0)) for d in range(1, 8)), Decimal(0))
    prev7 = sum(
        (usage.get(today - timedelta(days=d), Decimal(0)) for d in range(8, 15)), Decimal(0)
    )
    trend = Decimal(1)
    if prev7 > 0:
        trend = min(max(last7 / prev7, 1 - TREND_LIMIT), 1 + TREND_LIMIT)
    trend = trend.quantize(Decimal("0.01"))

    result = []
    for day in days:
        same_weekday = [
            today - timedelta(days=d)
            for d in range(1, HISTORY_DAYS + 1)
            if (today - timedelta(days=d)).weekday() == day.weekday()
        ]
        base = sum((usage.get(d, Decimal(0)) for d in same_weekday), Decimal(0))
        base = base / len(same_weekday) if same_weekday else Decimal(0)
        q = base * trend
        holiday = signals.holidays.get(day)
        if holiday:
            q *= 1 + Decimal(restaurant.holiday_uplift_pct) / 100
        rain = signals.rain.get(day)
        if rain is not None and rain >= RAIN_THRESHOLD:
            q *= 1 + Decimal(restaurant.rain_uplift_pct) / 100
        result.append(DayForecast(day, qty(base), trend, holiday, rain, qty(q)))
    return result, trend


@dataclass
class PlanLine:
    item: Item
    supplier: Supplier | None
    unit_price: Decimal
    agreed_price: Decimal
    lead_days: int
    review_days: int
    need: Decimal
    daily: Decimal
    safety: Decimal
    on_hand: Decimal
    on_order_in_time: Decimal
    on_order_late: Decimal
    shortfall: Decimal
    order_quantity: Decimal
    days: list[DayForecast] = field(default_factory=list)
    trend: Decimal = Decimal(1)

    def calculation(self) -> dict:
        return {
            "formula": "Q = max(0, D × (L + R) + S − I − O_in_time), rounded up to pack size",
            "daily_need": float(self.daily),
            "lead_days": self.lead_days,
            "review_days": self.review_days,
            "need": float(self.need),
            "safety": float(self.safety),
            "on_hand": float(self.on_hand),
            "on_order_in_time": float(self.on_order_in_time),
            "on_order_late": float(self.on_order_late),
            "shortfall": float(self.shortfall),
            "pack_size": float(self.item.pack_size),
            "order_quantity": float(self.order_quantity),
            "trend": float(self.trend),
            "text": (
                f"{_n(self.daily, 1)} × ({self.lead_days} + {self.review_days}) + "
                f"{_n(self.safety)} − {_n(self.on_hand)} − {_n(self.on_order_in_time)} = "
                f"{_n(self.shortfall, 1)} → order {_n(self.order_quantity)} {self.item.unit} "
                f"(packs of {_n(self.item.pack_size)})"
            ),
            "days": [
                {
                    "date": d.day.isoformat(),
                    "base": float(d.base),
                    "holiday": d.holiday,
                    "rain": d.rain,
                    "forecast": float(d.quantity),
                }
                for d in self.days
            ],
        }


def _n(value, places: int | None = None) -> str:
    """Readable number: 4.000 → 4, 20.095 → 20.1 (with places=1)."""
    d = Decimal(value)
    if places is not None:
        d = d.quantize(Decimal(1).scaleb(-places))
    text = f"{d.normalize():f}"
    return text


def order_quantity(
    daily: Decimal,
    lead: int,
    review: int,
    safety: Decimal,
    on_hand: Decimal,
    on_order_in_time: Decimal,
    pack: Decimal,
) -> tuple[Decimal, Decimal]:
    """The formula on its own (used by tests). Returns (shortfall, rounded order)."""
    shortfall = qty(max(Decimal(0), daily * (lead + review) + safety - on_hand - on_order_in_time))
    return shortfall, round_up_to_pack(shortfall, pack)


def on_order(db: Session, item_id: str, today: date, lead_days: int) -> tuple[Decimal, Decimal]:
    """Open order quantities: (arriving in time, arriving too late to count)."""
    rows = db.execute(
        select(OrderLine, PurchaseOrder.expected_delivery, PurchaseOrder.status)
        .join(PurchaseOrder, OrderLine.order_id == PurchaseOrder.id)
        .where(OrderLine.item_id == item_id, PurchaseOrder.status.in_(OPEN_STATUSES))
    ).all()
    in_time, late = Decimal(0), Decimal(0)
    horizon = today + timedelta(days=lead_days)
    for line, expected, status in rows:
        remaining = Decimal(line.quantity) - Decimal(line.received_quantity or 0)
        if remaining <= 0:
            continue
        # The missing part of a short delivery isn't relied on until the supplier confirms it.
        if status == "partly_received" or expected is None or not today <= expected <= horizon:
            late += remaining
            continue
        if line.confirmed_quantity is not None:  # the supplier said only part comes on time
            now = min(Decimal(line.confirmed_quantity), remaining)
            in_time += now
            rest = remaining - now
            if line.backorder_date and line.backorder_date <= horizon:
                in_time += rest
            else:
                late += rest
        else:
            in_time += remaining
    return qty(in_time), qty(late)


def build_plan(
    db: Session, restaurant: Restaurant, today: date, signals: Signals
) -> list[PlanLine]:
    usage = daily_usage(db, restaurant.id, today)
    items = db.scalars(select(Item).where(Item.restaurant_id == restaurant.id).order_by(Item.name))
    plan = []
    for item in items:
        supplier = (
            db.get(Supplier, item.preferred_supplier_id) if item.preferred_supplier_id else None
        )
        price = None
        if supplier:
            price = db.scalar(
                select(ItemSupplier).where(
                    ItemSupplier.item_id == item.id, ItemSupplier.supplier_id == supplier.id
                )
            )
        lead = supplier.lead_time_days if supplier else 1
        review = restaurant.review_period_days
        days = [today + timedelta(days=d) for d in range(1, lead + review + 1)]
        per_day, trend = forecast_item(usage.get(item.id, {}), today, days, restaurant, signals)
        need = qty(sum((d.quantity for d in per_day), Decimal(0)))
        daily = qty(need / (lead + review))
        in_time, late = on_order(db, item.id, today, lead)
        shortfall, order_qty = order_quantity(
            daily,
            lead,
            review,
            Decimal(item.safety_stock),
            Decimal(item.on_hand),
            in_time,
            Decimal(item.pack_size),
        )
        plan.append(
            PlanLine(
                item=item,
                supplier=supplier,
                unit_price=money(price.unit_price) if price else Decimal(0),
                agreed_price=money(price.agreed_price) if price else Decimal(0),
                lead_days=lead,
                review_days=review,
                need=need,
                daily=daily,
                safety=qty(item.safety_stock),
                on_hand=qty(item.on_hand),
                on_order_in_time=in_time,
                on_order_late=late,
                shortfall=shortfall,
                order_quantity=order_qty,
                days=per_day,
                trend=trend,
            )
        )
    return plan


def plan_by_supplier(plan: list[PlanLine]) -> dict[str, list[PlanLine]]:
    groups: dict[str, list[PlanLine]] = defaultdict(list)
    for line in plan:
        if line.order_quantity > 0 and line.supplier:
            groups[line.supplier.id].append(line)
    return groups
