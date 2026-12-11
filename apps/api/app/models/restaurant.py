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
    latitude: Mapped[float] = mapped_column(default=9.03)  # Open-Meteo weather (Addis Ababa)
    longitude: Mapped[float] = mapped_column(default=38.74)
    currency: Mapped[str] = mapped_column(String(3), default="ETB")

    # Spending rules (policy engine). Defaults are safe from day one.
    single_order_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("15000"))
    daily_spend_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("40000"))
    max_price_rise_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("5"))
    auto_send_enabled: Mapped[bool] = mapped_column(default=True)

    # Forecast assumptions, shown separately in every calculation.
    holiday_uplift_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("20"))
    rain_uplift_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("-5"))
    review_period_days: Mapped[int] = mapped_column(default=1)
    # Dish margin watch: alert when ingredients cost more than this share of the menu price.
    target_food_cost_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("35"))
    # Cash available for purchases today. Empty = no limit. Short cash → prioritised orders.
    cash_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
