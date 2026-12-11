"""Small shared helpers: exact money and quantity rounding, today's date, activity log."""

from datetime import date, datetime
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import ActivityLog, Restaurant

Q3 = Decimal("0.001")
Q2 = Decimal("0.01")


def qty(value) -> Decimal:
    return Decimal(str(value)).quantize(Q3, rounding=ROUND_HALF_UP)


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Q2, rounding=ROUND_HALF_UP)


def round_up_to_pack(quantity: Decimal, pack: Decimal) -> Decimal:
    if quantity <= 0:
        return Decimal("0")
    if pack <= 0:
        return qty(quantity)
    packs = (quantity / pack).to_integral_value(rounding=ROUND_CEILING)
    return qty(packs * pack)


def local_today(restaurant: Restaurant) -> date:
    return datetime.now(ZoneInfo(restaurant.timezone)).date()


def log(
    db: Session,
    restaurant_id: str,
    actor: str,
    action: str,
    summary: str,
    status: str = "ok",
    run_id: str | None = None,
    **details,
) -> ActivityLog:
    entry = ActivityLog(
        restaurant_id=restaurant_id,
        actor=actor,
        action=action,
        summary=summary,
        status=status,
        run_id=run_id,
        details=_jsonable(details),
    )
    db.add(entry)
    return entry


def _jsonable(value):
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value
