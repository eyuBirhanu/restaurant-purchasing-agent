from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class MenuItem(IdMixin, TimestampMixin, Base):
    __tablename__ = "menu_items"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    pos_code: Mapped[str] = mapped_column(String(40))  # code used in the POS export
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    recipe: Mapped[list[RecipeLine]] = relationship(cascade="all, delete-orphan")


class RecipeLine(IdMixin, Base):
    __tablename__ = "recipe_lines"

    menu_item_id: Mapped[str] = mapped_column(ForeignKey("menu_items.id"), index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 4))  # in the item's unit, per portion


class SalesImport(IdMixin, TimestampMixin, Base):
    __tablename__ = "sales_imports"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    rows_total: Mapped[int] = mapped_column(default=0)
    rows_new: Mapped[int] = mapped_column(default=0)
    rows_duplicate: Mapped[int] = mapped_column(default=0)
    rows_rejected: Mapped[int] = mapped_column(default=0)
    errors: Mapped[str | None] = mapped_column(Text)


class Sale(IdMixin, Base):
    """One POS line. pos_sale_id is unique per restaurant, so importing the same file twice
    changes nothing, and two restaurants' tills can reuse the same IDs."""

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "pos_sale_id", name="uq_sales_restaurant_pos_sale"),
    )

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    pos_sale_id: Mapped[str] = mapped_column(String(64))
    sold_on: Mapped[date] = mapped_column(Date, index=True)
    menu_item_id: Mapped[str] = mapped_column(ForeignKey("menu_items.id"), index=True)
    quantity: Mapped[int] = mapped_column()
    import_id: Mapped[str | None] = mapped_column(ForeignKey("sales_imports.id"))
