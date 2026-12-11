from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin

GRANT_MODES = ("once", "task", "window", "always", "deny")


class ApprovalGrant(IdMixin, TimestampMixin, Base):
    """A permission the manager gave. Checked by the gate before every send."""

    __tablename__ = "approval_grants"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    mode: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(40), default="send_purchase_order")
    order_id: Mapped[str | None] = mapped_column(ForeignKey("purchase_orders.id"))  # once
    order_version: Mapped[int | None] = mapped_column()  # editing the order cancels it
    task_key: Mapped[str | None] = mapped_column(String(80))  # task, e.g. morning:2026-12-12
    supplier_id: Mapped[str | None] = mapped_column(ForeignKey("suppliers.id"))  # always
    max_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # always
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # window
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # once
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    granted_by: Mapped[str] = mapped_column(String(255))
    note: Mapped[str | None] = mapped_column(Text)


class ApprovalLink(IdMixin, TimestampMixin, Base):
    """A one-time link in the morning email. Opening it never approves; confirming does."""

    __tablename__ = "approval_links"

    order_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
