from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class OutboundEmail(IdMixin, TimestampMixin, Base):
    """Every email the agent writes. idempotency_key: one row per email."""

    __tablename__ = "outbound_emails"
    __table_args__ = (UniqueConstraint("idempotency_key"),)

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30))  # purchase_order|summary|credit_request|reminder
    to_address: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default="draft"
    )  # draft|sending|sent|failed|withdrawn
    order_id: Mapped[str | None] = mapped_column(ForeignKey("purchase_orders.id"))
    provider_id: Mapped[str | None] = mapped_column(String(64))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
