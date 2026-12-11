from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin

ROLES = ("manager", "staff")


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20), default="manager")  # manager | staff
    password_hash: Mapped[str | None] = mapped_column(String(255))  # demo logins only
