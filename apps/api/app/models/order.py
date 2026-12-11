from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin

ORDER_STATUSES = (
    "draft",
    "awaiting_approval",
    "approved",
    "sent",
    "partly_received",
    "received",
    "closed",
    "rejected",
    "failed",
    "cancelled",
)


class PurchaseOrder(IdMixin, TimestampMixin, Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (UniqueConstraint("idempotency_key"),)

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), index=True)
    number: Mapped[int] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    run_key: Mapped[str | None] = mapped_column(String(80), index=True)  # task scope
    reason: Mapped[str | None] = mapped_column(Text)  # plain-language explanation
    policy_result: Mapped[dict] = mapped_column(JSON, default=dict)  # {allowed, reasons[]}
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    order_date: Mapped[date] = mapped_column(Date)
    expected_delivery: Mapped[date | None] = mapped_column(Date)
    version: Mapped[int] = mapped_column(default=1)  # editing bumps it; approvals bind to it
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gmail_message_id: Mapped[str | None] = mapped_column(String(64))
    calendar_event_id: Mapped[str | None] = mapped_column(String(128))
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    is_emergency: Mapped[bool] = mapped_column(default=False)  # always needs approval
    supplier_updates: Mapped[list] = mapped_column(JSON, default=list)  # replies and their impact

    lines: Mapped[list[OrderLine]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderLine(IdMixin, Base):
    __tablename__ = "po_lines"

    order_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # price agreed on this order
    received_quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    # Set when the supplier says less will come on the delivery date; the rest comes later.
    confirmed_quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    backorder_date: Mapped[date | None] = mapped_column(Date)
    calculation: Mapped[dict] = mapped_column(JSON, default=dict)  # every part of the formula

    order: Mapped[PurchaseOrder] = relationship(back_populates="lines")


class GoodsReceipt(IdMixin, TimestampMixin, Base):
    """What staff confirmed actually arrived. One per order."""

    __tablename__ = "goods_receipts"

    order_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), unique=True)
    received_by: Mapped[str] = mapped_column(String(255))
    received_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
