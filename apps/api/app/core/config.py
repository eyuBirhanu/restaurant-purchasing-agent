"""All settings come from environment variables (or a local .env file)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # apps/api/.env, wherever the server is started from. Real environment variables win.
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )

    app_env: str = "development"
    database_url: str = "sqlite:///./local.db"
    web_origin: str = "http://localhost:3000"
    public_web_url: str = "http://localhost:3000"

    cron_secret: str = Field(default="", repr=False)
    approval_link_secret: str = Field(default="dev-only-change-me", repr=False)

    gemini_api_key: str = Field(default="", repr=False)
    # Everyday work (reading messages, choosing actions): 15 RPM / 500 RPD on the free tier.
    gemini_model: str = "gemini-3.5-flash-lite"
    # Used when the main model is busy (503) or out of daily quota: another 500 RPD.
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    # Hard trade-offs only (budget cuts, supplier choice): 5 RPM / 20 RPD, so used sparingly.
    gemini_reasoning_model: str = "gemini-3.6-flash"

    google_client_id: str = ""
    google_client_secret: str = Field(default="", repr=False)
    google_redirect_uri: str = "http://localhost:8000/v1/google/callback"

    demo_manager_email: str = "manager@example.com"
    demo_supplier_email: str = "supplier@example.com"
    demo_password: str = Field(default="", repr=False)  # demo logins; empty disables them

    agent_max_steps: int = 6
    agent_daily_token_budget: int = 200_000

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
