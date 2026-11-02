from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Secrets:
    gemini_api_key: str | None
    gemini_model: str | None
    gmail_address: str | None
    gmail_app_password: str | None
    recipient_email: str | None


def load_yaml(name: str) -> dict[str, Any]:
    with open(ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_secrets() -> Secrets:
    """Secrets come only from the environment (.env locally, GitHub Secrets in CI)."""
    load_dotenv(ROOT / ".env")

    def env(key: str) -> str | None:
        value = (os.getenv(key) or "").strip()
        return value or None

    return Secrets(
        gemini_api_key=env("GEMINI_API_KEY"),
        gemini_model=env("GEMINI_MODEL"),
        gmail_address=env("GMAIL_ADDRESS"),
        gmail_app_password=env("GMAIL_APP_PASSWORD"),
        recipient_email=env("RECIPIENT_EMAIL") or env("GMAIL_ADDRESS"),
    )
