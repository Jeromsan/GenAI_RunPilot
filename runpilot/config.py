"""Environment-backed settings for RunPilot."""

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlparse

from dotenv import load_dotenv


class ConfigurationError(ValueError):
    """Raised when required RunPilot configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str
    base_url: str | None
    timeout_seconds: float
    journal_path: Path


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Load settings from the environment, reading a local .env when present."""
    if environ is None:
        load_dotenv()
        import os

        environ = os.environ

    api_key = environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ConfigurationError(
            "OPENAI_API_KEY is missing. Copy .env.example to .env and configure a key."
        )

    try:
        timeout_seconds = float(environ.get("OPENAI_TIMEOUT_SECONDS", "30"))
    except ValueError as exc:
        raise ConfigurationError("OPENAI_TIMEOUT_SECONDS must be a number.") from exc
    if timeout_seconds <= 0:
        raise ConfigurationError("OPENAI_TIMEOUT_SECONDS must be greater than zero.")

    model = environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
    if not model:
        raise ConfigurationError("OPENAI_MODEL must not be empty.")

    base_url = environ.get("OPENAI_BASE_URL", "").strip() or "https://api.openai.com/v1"
    parsed_url = urlparse(base_url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        raise ConfigurationError("OPENAI_BASE_URL must be an http:// or https:// URL.")
    journal_path = Path(
        environ.get("RUNPILOT_JOURNAL_PATH", "results/runs.jsonl").strip()
    )
    return Settings(
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout_seconds=timeout_seconds,
        journal_path=journal_path,
    )
