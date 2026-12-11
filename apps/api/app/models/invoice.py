from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class Invoice(IdMixin, TimestampMixin, Base):
    """A supplier invoice read from a photo. (supplier, invoice_number) is unique."""

    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("supplier_id", "invoice_number"),)

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    supplier_id: Mapped[str | None] = mapped_column(ForeignKey("suppliers.id"))
    order_id: Mapped[str | None] = mapped_column(ForeignKey("purchase_orders.id"))
    invoice_number: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="review")  # matched|disputed|review
    image: Mapped[bytes | None] = mapped_column(LargeBinary)
    image_mime: Mapped[str | None] = mapped_column(String(40))
    extracted: Mapped[dict] = mapped_column(JSON, default=dict)  # raw structured output
    invoice_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    disputed_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    findings: Mapped[list] = mapped_column(JSON, default=list)
    review_notes: Mapped[list] = mapped_column(JSON, default=list)

    lines: Mapped[list[InvoiceLine]] = relationship(cascade="all, delete-orphan")


class InvoiceLine(IdMixin, Base):
    __tablename__ = "invoice_lines"

    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    description: Mapped[str] = mapped_column(String(255))
    item_id: Mapped[str | None] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit: Mapped[str | None] = mapped_column(String(20))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class CreditRequest(IdMixin, TimestampMixin, Base):
    """A disputed amount. Counts as 'recovered' only when the supplier issues the credit."""

    __tablename__ = "credit_requests"

    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft|sent|credited|closed
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gmail_message_id: Mapped[str | None] = mapped_column(String(64))
