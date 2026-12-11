from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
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
    reliability: Mapped[float] = mapped_column(default=1.0)  # share of on-time deliveries


class Item(IdMixin, TimestampMixin, Base):
    __tablename__ = "items"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), default="produce")
    unit: Mapped[str] = mapped_column(String(20))  # kg, l, piece, crate
    on_hand: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0"))
    par_level: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    safety_stock: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0"))
    avg_daily_usage: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0"))
    pack_size: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1"))
    earliest_expiry: Mapped[date | None] = mapped_column(Date)
    preferred_supplier_id: Mapped[str | None] = mapped_column(ForeignKey("suppliers.id"))

    suppliers: Mapped[list[ItemSupplier]] = relationship(back_populates="item")


class ItemSupplier(IdMixin, Base):
    __tablename__ = "item_suppliers"

    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), index=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    item: Mapped[Item] = relationship(back_populates="suppliers")


class StockMovement(IdMixin, TimestampMixin, Base):
    __tablename__ = "stock_movements"

    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # usage | delivery | correction | waste
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))  # signed change to on_hand
    source: Mapped[str] = mapped_column(String(20), default="web")  # web | chat | email | system
    source_text: Mapped[str | None] = mapped_column(Text)  # the original message, for traceability
    undone_by_id: Mapped[str | None] = mapped_column(String(32))
