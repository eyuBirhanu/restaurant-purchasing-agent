"""Stock counts: expected (from the ledger) vs counted, priced in birr. Never called theft."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Item, ItemSupplier, Restaurant, StockCount
from app.services import ledger
from app.services.common import local_today, log, money, qty

REASONS = {
    "recount": "Counted again; the first count was wrong",
    "waste": "Unrecorded waste or spoilage",
    "staff_meal": "Staff meals not recorded",
    "investigate": "Unexplained; investigate later",
}


def unit_cost(db: Session, item: Item) -> Decimal:
    price = db.scalar(
        select(ItemSupplier.agreed_price).where(
            ItemSupplier.item_id == item.id, ItemSupplier.supplier_id == item.preferred_supplier_id
        )
    )
    return money(price or 0)


def record_count(
    db: Session, restaurant: Restaurant, item: Item, counted: Decimal, by: str
) -> StockCount:
    if counted < 0:
        raise AppError(422, "bad_quantity", "A count can't be negative.")
    expected = qty(item.on_hand)
    gap = qty(qty(counted) - expected)
    count = StockCount(
        item_id=item.id,
        counted_on=local_today(restaurant),
        expected_quantity=expected,
        counted_quantity=qty(counted),
        gap_quantity=gap,
        gap_value=money(gap * unit_cost(db, item)),
        status="open" if gap < 0 else "confirmed",
        counted_by=by,
    )
    db.add(count)
    db.flush()
    if gap != 0:  # the ledger now matches what is physically there
        ledger.record(
            db,
            item,
            "count",
            gap,
            count.counted_on,
            "count",
            count.id,
            note=f"Count: expected {expected}, counted {qty(counted)}",
        )
    if gap < 0:
        log(
            db,
            restaurant.id,
            "agent",
            "stock_gap",
            f"{item.name} is {abs(gap):f} {item.unit} below expected "
            f"(ETB {abs(count.gap_value):,}). No recorded waste explains it. Please confirm the "
            "count or record the reason.",
            status="warning",
            count_id=count.id,
        )
    return count


def replace_count(
    db: Session, restaurant: Restaurant, earlier: StockCount, counted: Decimal, by: str
) -> StockCount:
    """A correction ("sorry, I meant 14"): undo the earlier count's stock change, then count
    again against what was expected before it, so no false gap is left behind."""
    item = db.get(Item, earlier.item_id)
    if earlier.gap_quantity != 0:
        ledger.record(
            db,
            item,
            "count",
            -qty(earlier.gap_quantity),
            local_today(restaurant),
            "count_reversal",
            earlier.id,
            note=f"Count of {earlier.counted_quantity} replaced by {qty(counted)}",
        )
    earlier.status = "replaced"
    return record_count(db, restaurant, item, counted, by)


def resolve(
    db: Session, restaurant: Restaurant, count: StockCount, reason: str, note: str | None, by: str
) -> StockCount:
    if reason not in REASONS:
        raise AppError(422, "bad_reason", "Unknown reason.")
    count.reason, count.note = reason, note
    count.status = "open" if reason == "investigate" else "explained"
    item = db.get(Item, count.item_id)
    log(
        db,
        restaurant.id,
        "manager",
        "stock_gap_resolved",
        f"{item.name} gap ({abs(count.gap_value):,} ETB): {REASONS[reason]}.",
        by=by,
    )
    return count


def suggested(db: Session, restaurant: Restaurant, limit: int = 3) -> list[dict]:
    """The items most worth counting today: value that could be wrong since the last count.

    score = daily use × unit cost × days since last count (max 14), doubled after a gap.
    """
    from app.services import forecast

    today = local_today(restaurant)
    usage = forecast.daily_usage(db, restaurant.id, today)
    out = []
    for item in db.scalars(select(Item).where(Item.restaurant_id == restaurant.id)):
        last = db.scalar(
            select(StockCount)
            .where(StockCount.item_id == item.id)
            .order_by(StockCount.created_at.desc())
            .limit(1)
        )
        days = min((today - last.counted_on).days, 14) if last else 14
        if days == 0:
            continue
        per_day = sum(usage.get(item.id, {}).values(), Decimal(0)) / forecast.HISTORY_DAYS
        value = per_day * unit_cost(db, item) * days
        had_gap = bool(last and last.gap_quantity < 0)
        score = value * (2 if had_gap else 1)
        reason = (
            f"about ETB {money(per_day * unit_cost(db, item)):,.0f} used a day; "
            + (f"last counted {days} day(s) ago" if last else "not counted for 2 weeks")
            + ("; the last count had a gap" if had_gap else "")
        )
        out.append(
            {
                "item_id": item.id,
                "item": item.name,
                "unit": item.unit,
                "score": float(money(score)),
                "reason": reason,
                "expected": float(item.on_hand),
            }
        )
    out.sort(key=lambda x: -x["score"])
    return out[:limit]
