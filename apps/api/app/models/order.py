from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin

ORDER_STATUSES = (
    "draft",
    "awaiting_approval",
    "approved",
    "sent",
    "confirmed",
    "delivered",
    "late",
    "failed",
    "rejected",
    "cancelled",
)


class PurchaseOrder(IdMixin, TimestampMixin, Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (UniqueConstraint("idempotency_key"),)

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), index=True)
    number: Mapped[int] = mapped_column(index=True)  # human-friendly: PO #12
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(80))  # e.g. morning:2026-12-12:supplier
    reason: Mapped[str | None] = mapped_column(Text)  # agent's plain-language explanation
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    expected_delivery: Mapped[date | None] = mapped_column(Date)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gmail_thread_id: Mapped[str | None] = mapped_column(String(64))
    calendar_event_id: Mapped[str | None] = mapped_column(String(128))
    last_error: Mapped[str | None] = mapped_column(Text)

    lines: Mapped[list[OrderLine]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderLine(IdMixin, Base):
    __tablename__ = "po_lines"

    order_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    calculation: Mapped[str | None] = mapped_column(Text)  # "6 × (2+1) + 4 − 8 − 0 = 14 → 20"

    order: Mapped[PurchaseOrder] = relationship(back_populates="lines")
