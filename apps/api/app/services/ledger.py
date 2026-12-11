"""The stock ledger. Every change is a movement; on_hand is always the sum of movements."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Item, StockMovement
from app.services.common import qty


def record(
    db: Session,
    item: Item,
    kind: str,
    quantity: Decimal,
    occurred_on: date,
    source_type: str,
    source_id: str,
    note: str | None = None,
) -> StockMovement | None:
    """Adds one movement. Returns None if this exact source was already recorded."""
    exists = db.scalar(
        select(StockMovement.id).where(
            StockMovement.source_type == source_type,
            StockMovement.source_id == source_id,
            StockMovement.item_id == item.id,
        )
    )
    if exists:
        return None
    movement = StockMovement(
        item_id=item.id,
        kind=kind,
        quantity=qty(quantity),
        occurred_on=occurred_on,
        source_type=source_type,
        source_id=source_id,
        note=note,
    )
    db.add(movement)
    item.on_hand = qty(Decimal(item.on_hand) + movement.quantity)
    return movement


def ledger_balance(db: Session, item_id: str) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(StockMovement.quantity), 0)).where(
            StockMovement.item_id == item_id, StockMovement.undone.is_(False)
        )
    )
    return qty(total or 0)
