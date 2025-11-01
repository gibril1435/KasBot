"""Configuration utilities for the Telegram petty cash bot project."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

# Load variables from the .env file if present.
load_dotenv(ENV_PATH)


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Environment variable '{name}' is not set")
    return value

@dataclass(frozen=True)
class Config:
    telegram_bot_token: str = _require_env("TELEGRAM_BOT_TOKEN")
    db_host: str = _require_env("DB_HOST")
    db_user: str = _require_env("DB_USER")
    db_password: str = _require_env("DB_PASSWORD")
    db_name: str = _require_env("DB_NAME")
    admin_password: str = _require_env("ADMIN_PASSWORD")
    qris_image_url: str = _require_env("QRIS_IMAGE_URL")

    # Optional overrides
    timezone: str = os.getenv("APP_TIMEZONE", "Asia/Jakarta")
    monthly_fee: int = int(os.getenv("MONTHLY_FEE", "10000"))
    uploads_dir: Path = BASE_DIR / "uploads"

    def ensure_uploads_dir(self) -> Path:
        """Ensure the uploads directory exists and return it."""
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        return self.uploads_dir


config = Config()


