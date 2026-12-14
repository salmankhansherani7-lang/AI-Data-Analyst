"""Central configuration, constants, and secure environment helpers."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
LOGO_PATH = ASSETS_DIR / "logo.png"
SAMPLE_DATA_PATH = SAMPLE_DATA_DIR / "sample_sales.csv"

APP_TITLE = "AI Data Analyst"
APP_SUBTITLE = "Upload Your Data. Ask Anything. Discover Insights."

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
AVAILABLE_GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
]

SUPPORTED_EXTENSIONS = (".csv", ".xlsx", ".xls")
MAX_FILE_SIZE_MB = 50
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
LARGE_ROW_WARNING_THRESHOLD = 100_000
MAX_PREVIEW_ROWS = 500
MAX_AI_SAMPLE_ROWS = 12


def load_environment() -> None:
    """Load environment variables from the local .env file if present."""
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(override=False)


def get_configured_api_key(session_key: str | None = None) -> str:
    """Resolve Gemini API key securely from session, Streamlit secrets, or env.

    Priority:
    1. Explicit session key entered by user in Settings (not persisted to disk).
    2. Environment variable GEMINI_API_KEY (including .env via python-dotenv).
    3. Streamlit st.secrets["GEMINI_API_KEY"] if running inside Streamlit.
    """
    if session_key and session_key.strip():
        return session_key.strip()

    load_environment()
    env_val = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_val and not _is_placeholder_key(env_val):
        return env_val

    try:
        import streamlit as st

        secret_val = st.secrets.get("GEMINI_API_KEY", "")
        if isinstance(secret_val, str) and secret_val.strip() and not _is_placeholder_key(secret_val):
            return secret_val.strip()
    except Exception:
        pass

    return ""


def get_default_model() -> str:
    """Return configured default Gemini model."""
    load_environment()
    model = os.environ.get("GEMINI_MODEL", "").strip()
    if model:
        return model
    try:
        import streamlit as st

        secret_model = st.secrets.get("GEMINI_MODEL", "")
        if isinstance(secret_model, str) and secret_model.strip():
            return secret_model.strip()
    except Exception:
        pass
    return DEFAULT_GEMINI_MODEL


def _is_placeholder_key(value: str) -> bool:
    lowered = value.strip().lower()
    return lowered in {
        "",
        "your_gemini_api_key_here",
        "your_api_key_here",
        "replace_with_your_key",
        "changeme",
    }


def mask_api_key(api_key: str | None) -> str:
    """Return a non-sensitive masked display string for an API key."""
    if not api_key or not api_key.strip():
        return "Not configured"
    cleaned = api_key.strip()
    if len(cleaned) <= 8:
        return "*" * len(cleaned)
    return f"{cleaned[:3]}...{cleaned[-4:]}"
