from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # --- Scraping ---
    check_interval_minutes: int = 30
    request_timeout_seconds: int = 20
    user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )

    # --- Region keywords (comma-separated) ---
    # Example: "Шевченківський,Оболонь,вул. Хрещатик"
    region_keywords: str = ""

    # --- Telegram ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # --- Email ---
    email_enabled: bool = False
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = ""
    email_to: str = ""

    # --- Storage ---
    database_url: str = "sqlite:///data/outages.db"

    @field_validator("region_keywords", mode="before")
    @classmethod
    def strip_keywords(cls, v: str) -> str:
        return v.strip()

    @property
    def region_keywords_list(self) -> list[str]:
        if not self.region_keywords:
            return []
        return [kw.strip() for kw in self.region_keywords.split(",") if kw.strip()]

    @property
    def email_to_list(self) -> list[str]:
        if not self.email_to:
            return []
        return [addr.strip() for addr in self.email_to.split(",") if addr.strip()]


settings = Settings()
