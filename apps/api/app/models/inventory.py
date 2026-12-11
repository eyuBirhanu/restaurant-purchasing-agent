from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class Supplier(IdMixin, TimestampMixin, Base):
    __tablename__ = "suppliers"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255))
    contact_name: Mapped[str | None] = mapped_column(String(120))
    lead_time_days: Mapped[int] = mapped_column(default=1)
    approved: Mapped[bool] = mapped_column(default=True)  # policy: approved suppliers
    reliability: Mapped[float] = mapped_column(default=1.0)


class Item(IdMixin, TimestampMixin, Base):
    """An ingredient. Stock on hand is the sum of its ledger (kept in on_hand for speed)."""

    __tablename__ = "items"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), default="produce")
    unit: Mapped[str] = mapped_column(String(20))  # kg, l, piece
    on_hand: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0"))
    safety_stock: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0"))
    pack_size: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1"))
    earliest_expiry: Mapped[date | None] = mapped_column(Date)
    preferred_supplier_id: Mapped[str | None] = mapped_column(ForeignKey("suppliers.id"))
    aliases: Mapped[str | None] = mapped_column(Text)  # comma-separated names on invoices

    suppliers: Mapped[list[ItemSupplier]] = relationship(back_populates="item")


class ItemSupplier(IdMixin, Base):
    """What a supplier charges. agreed_price is the last price the restaurant accepted."""

    __tablename__ = "item_suppliers"
    __table_args__ = (UniqueConstraint("item_id", "supplier_id"),)

    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), index=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # current quoted price
    agreed_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # last accepted price

    item: Mapped[Item] = relationship(back_populates="suppliers")


class StockMovement(IdMixin, TimestampMixin, Base):
    """The stock ledger. One row per change; (source_type, source_id, item_id) is unique."""

    __tablename__ = "stock_movements"
    __table_args__ = (UniqueConstraint("source_type", "source_id", "item_id"),)

    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # opening|sale|delivery|waste|count|correction
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))  # signed change to on_hand
    occurred_on: Mapped[date] = mapped_column(Date, index=True)
    source_type: Mapped[str] = mapped_column(String(20))  # seed|sales_import|receipt|chat|count|web
    source_id: Mapped[str] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)
    undone: Mapped[bool] = mapped_column(default=False)
