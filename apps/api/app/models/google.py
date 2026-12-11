from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class GoogleCredential(IdMixin, TimestampMixin, Base):
    """OAuth tokens for Gmail and Calendar. Testing-mode refresh tokens last 7 days."""

    __tablename__ = "google_credentials"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), unique=True)
    email: Mapped[str] = mapped_column(String(255))
    refresh_token: Mapped[str] = mapped_column(Text)
    scopes: Mapped[str] = mapped_column(Text)
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
