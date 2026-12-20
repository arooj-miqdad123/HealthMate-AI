"""Application configuration and secure environment loading for HealthMate AI."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from a local .env file if present.
load_dotenv()

BASE_DIR: Path = Path(__file__).resolve().parent.parent

APP_NAME: str = "HealthMate AI"
APP_SUBTITLE: str = "Intelligent Healthcare Assistance"
EDUCATIONAL_BADGE: str = "Educational Healthcare Assistance"

DISCLAIMER_TEXT: str = (
    "This assessment is intended for general educational and informational purposes only. "
    "It does not provide a medical diagnosis and is not a substitute for professional medical "
    "advice, examination, or treatment. Always consult a qualified healthcare professional "
    "regarding medical concerns."
)

EMERGENCY_LIMITATION_NOTE: str = (
    "This safety check highlights common warning signs only and "
    "cannot detect every possible medical emergency."
)

# Configurable emergency contacts (Pakistan defaults).
EMERGENCY_CONTACT_RESCUE: str = os.getenv("EMERGENCY_CONTACT_RESCUE", "1122").strip() or "1122"
EMERGENCY_CONTACT_EDHI: str = os.getenv("EMERGENCY_CONTACT_EDHI", "115").strip() or "115"
# Optional mental-health helpline — left empty by default until verified by project owner.
MENTAL_HEALTH_HELPLINE: str = os.getenv("MENTAL_HEALTH_HELPLINE", "").strip()


def get_emergency_contacts_text(include_mental_health: bool = False) -> str:
    """Return formatted local emergency contact numbers."""
    base = f"Rescue {EMERGENCY_CONTACT_RESCUE} or Edhi {EMERGENCY_CONTACT_EDHI}"
    if include_mental_health and MENTAL_HEALTH_HELPLINE:
        return f"{base}, or mental-health support at {MENTAL_HEALTH_HELPLINE}"
    return base


DEFAULT_GEMINI_MODEL: str = "gemini-3.5-flash-lite"

ROLE_ADMIN: str = "ADMIN"
ROLE_PATIENT: str = "PATIENT"

_PLACEHOLDER_KEYS = {
    "",
    "your_gemini_api_key_here",
    "your_api_key_here",
    "replace_with_your_api_key",
}


def get_gemini_api_key() -> str | None:
    """Return the configured Gemini API key, or None if missing/placeholder.

    This function never logs or prints the key value.
    """
    raw_key = os.getenv("GEMINI_API_KEY", "").strip()
    if raw_key.lower() in _PLACEHOLDER_KEYS:
        return None
    return raw_key


def get_gemini_model() -> str:
    """Return the configured Gemini model name."""
    model = os.getenv("GEMINI_MODEL", "").strip()
    return model or DEFAULT_GEMINI_MODEL


def is_gemini_configured() -> bool:
    """Return True when a non-placeholder Gemini API key is configured."""
    return get_gemini_api_key() is not None


def get_database_path() -> Path:
    """Return the SQLite database file path."""
    raw = os.getenv("HEALTHMATE_DB_PATH", "").strip()
    if raw:
        return Path(raw)
    return BASE_DIR / "data" / "healthmate.db"


def get_admin_bootstrap_config() -> dict[str, str] | None:
    """Return optional admin bootstrap credentials from environment variables.

    Never hardcodes credentials. Returns None unless email and password are set.
    """
    email = os.getenv("HEALTHMATE_ADMIN_EMAIL", "").strip()
    password = os.getenv("HEALTHMATE_ADMIN_PASSWORD", "")
    name = os.getenv("HEALTHMATE_ADMIN_NAME", "HealthMate Administrator").strip()
    if not email or not password:
        return None
    return {
        "full_name": name or "HealthMate Administrator",
        "email": email,
        "password": password,
    }
