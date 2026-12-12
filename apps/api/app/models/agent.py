from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import IdMixin, TimestampMixin


class AgentConversation(IdMixin, TimestampMixin, Base):
    """A saved chat between one person and the agent. Each message pair is an AgentRun."""

    __tablename__ = "agent_conversations"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(120))


class AgentRun(IdMixin, TimestampMixin, Base):
    """One full agent run: what started it, every step, the reply, tokens and time."""

    __tablename__ = "agent_runs"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    trigger: Mapped[str] = mapped_column(String(30))  # chat | morning_check | followup
    run_key: Mapped[str | None] = mapped_column(String(80), unique=True)  # dedupes cron runs
    status: Mapped[str] = mapped_column(String(20), default="running")  # running|ok|failed
    input_text: Mapped[str | None] = mapped_column(Text)
    reply_text: Mapped[str | None] = mapped_column(Text)
    steps: Mapped[list] = mapped_column(JSON, default=list)
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    duration_ms: Mapped[int] = mapped_column(default=0)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    conversation_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_conversations.id", ondelete="CASCADE"), index=True
    )


class ActivityLog(IdMixin, TimestampMixin, Base):
    """Human-readable feed: what happened, why, and the result."""

    __tablename__ = "activity_log"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("agent_runs.id"))
    actor: Mapped[str] = mapped_column(String(20))  # agent | manager | system
    action: Mapped[str] = mapped_column(String(60))
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="ok")  # ok | blocked | failed
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class AgentAction(IdMixin, TimestampMixin, Base):
    """An action the agent proposed in chat. Nothing happens until a person confirms it;
    confirming runs the same checked code as the buttons on the screens."""

    __tablename__ = "agent_actions"

    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("agent_runs.id"))
    kind: Mapped[str] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    title: Mapped[str] = mapped_column(String(255))
    details: Mapped[list] = mapped_column(JSON, default=list)
    manager_only: Mapped[bool] = mapped_column(default=True)
    status: Mapped[str] = mapped_column(
        String(20), default="pending"
    )  # pending|done|cancelled|failed
    result: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(255))
    proposed_by: Mapped[str] = mapped_column(String(255))
    decided_by: Mapped[str | None] = mapped_column(String(255))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
