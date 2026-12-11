from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class StockCount(IdMixin, TimestampMixin, Base):
    """A physical count and the gap against the ledger, priced in the restaurant's currency."""

    __tablename__ = "stock_counts"

    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"), index=True)
    counted_on: Mapped[date] = mapped_column(Date)
    expected_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    counted_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    gap_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))  # counted − expected
    gap_value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20), default="open")  # open|confirmed|explained
    reason: Mapped[str | None] = mapped_column(String(40))  # waste|staff_meal|recount|other
    note: Mapped[str | None] = mapped_column(Text)
    counted_by: Mapped[str] = mapped_column(String(255))
