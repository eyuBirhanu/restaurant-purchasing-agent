from decimal import Decimal

from sqlalchemy import Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class Restaurant(IdMixin, TimestampMixin, Base):
    __tablename__ = "restaurants"

    name: Mapped[str] = mapped_column(String(120))
    manager_email: Mapped[str] = mapped_column(String(255))
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Addis_Ababa")
    country_code: Mapped[str] = mapped_column(String(2), default="ET")  # Nager.Date holidays
    latitude: Mapped[float] = mapped_column(default=9.03)  # Open-Meteo weather
    longitude: Mapped[float] = mapped_column(default=38.74)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    weekly_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("1500"))
