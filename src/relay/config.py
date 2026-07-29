"""Configuration loading for Relay.

This module intentionally uses a tiny .env parser (instead of python-dotenv) to
keep dependencies minimal and predictable, mirroring the lightweight pattern used
by caspian-sdk.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    llm_model: str
    email_username: str
    telegram_bot_token: str
    owner_claim_code: str
    db_path: str


def _load_dotenv(dotenv_path: Path) -> None:
    """Load simple KEY=VALUE pairs into os.environ if not already set."""
    if not dotenv_path.exists():
        return

    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if value.startswith(('"', "'")) and value.endswith(('"', "'")) and len(value) >= 2:
            value = value[1:-1]

        os.environ.setdefault(key, value)


def get_settings(dotenv_path: str = ".env") -> Settings:
    """Return validated immutable settings for Relay runtime."""
    _load_dotenv(Path(dotenv_path))
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        llm_model=os.getenv("RELAY_LLM_MODEL", "gemini-2.5-flash"),
        email_username=os.getenv("RELAY_EMAIL_USERNAME", "relay"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        owner_claim_code=os.getenv("OWNER_CLAIM_CODE", ""),
        db_path=os.getenv("RELAY_DB_PATH", "relay.db"),
    )
