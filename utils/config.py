"""Application configuration management for QuerySense."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "none", "null"}

# Suggested Gemini Flash models supported by the google-genai SDK
RECOMMENDED_FLASH_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
]


@dataclass
class AppConfig:
    """Centralized runtime configuration loaded from environment variables."""

    app_name: str = "QuerySense"
    tagline: str = "Ask Naturally. Query Intelligently."
    version: str = "1.0.0"
    base_dir: Path = BASE_DIR

    # AI Provider settings
    ai_provider: str = "Google Gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Database settings
    db_backend: str = "sqlite"
    sqlite_db_path: Path = BASE_DIR / "data" / "sample.db"
    history_db_path: Path = BASE_DIR / "data" / "query_history.db"

    # Future PostgreSQL settings
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "querysense"
    postgres_user: str = ""
    postgres_password: str = ""

    # Safety & execution limits
    max_query_rows: int = 500
    query_timeout_seconds: int = 10

    def is_gemini_configured(self) -> bool:
        """Return True if a non-placeholder Gemini API key is present."""
        return self.gemini_api_key.strip().lower() not in PLACEHOLDER_KEYS

    def masked_api_key(self) -> str:
        """Return a safe status string without exposing any portion of the secret."""
        return "Configured (hidden)" if self.is_gemini_configured() else "Not configured"

    def get_database_display_info(self) -> dict[str, str]:
        """Return non-sensitive database connection details for UI display."""
        if self.db_backend == "postgresql":
            return {
                "backend": "PostgreSQL",
                "target": f"{self.postgres_host}:{self.postgres_port}/{self.postgres_db}",
                "mode": "Read-Only Query Execution",
            }
        return {
            "backend": "SQLite",
            "target": str(self.sqlite_db_path.relative_to(self.base_dir))
            if self.sqlite_db_path.is_relative_to(self.base_dir)
            else str(self.sqlite_db_path),
            "mode": "Read-Only (SQLite URI mode=ro)",
        }


def _resolve_path(raw_path: str, base_dir: Path) -> Path:
    path = Path(raw_path)
    return path if path.is_absolute() else (base_dir / path)


def _get_setting(key: str, default: str = "") -> str:
    """Read a setting from environment variables first, falling back to Streamlit secrets."""
    val = os.getenv(key, "").strip()
    if val and val.lower() not in PLACEHOLDER_KEYS:
        return val
    try:
        import streamlit as st

        if key in st.secrets:
            secret_val = str(st.secrets[key]).strip()
            if secret_val:
                return secret_val
    except Exception:
        pass
    return val or default


def get_config(reload_env: bool = False) -> AppConfig:
    """Load configuration from .env, environment variables, and Streamlit secrets."""
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file, override=reload_env)

    raw_key = _get_setting("GEMINI_API_KEY", "")
    raw_model = _get_setting("GEMINI_MODEL", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite"
    raw_backend = (_get_setting("DB_BACKEND", "sqlite") or "sqlite").lower()
    raw_sqlite = _get_setting("SQLITE_DB_PATH", "data/sample.db") or "data/sample.db"
    raw_history = _get_setting("HISTORY_DB_PATH", "data/query_history.db") or "data/query_history.db"

    try:
        max_rows = max(10, min(5000, int(_get_setting("MAX_QUERY_ROWS", "500"))))
    except ValueError:
        max_rows = 500

    try:
        timeout = max(1, min(60, int(_get_setting("QUERY_TIMEOUT_SECONDS", "10"))))
    except ValueError:
        timeout = 10

    try:
        pg_port = int(_get_setting("POSTGRES_PORT", "5432"))
    except ValueError:
        pg_port = 5432

    return AppConfig(
        gemini_api_key=raw_key,
        gemini_model=raw_model,
        db_backend=raw_backend,
        sqlite_db_path=_resolve_path(raw_sqlite, BASE_DIR),
        history_db_path=_resolve_path(raw_history, BASE_DIR),
        postgres_host=_get_setting("POSTGRES_HOST", "localhost"),
        postgres_port=pg_port,
        postgres_db=_get_setting("POSTGRES_DB", "querysense"),
        postgres_user=_get_setting("POSTGRES_USER", ""),
        postgres_password=_get_setting("POSTGRES_PASSWORD", ""),
        max_query_rows=max_rows,
        query_timeout_seconds=timeout,
    )
