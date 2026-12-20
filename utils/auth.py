"""Authentication, password hashing, and role-based access control for HealthMate AI."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
from typing import Any

from utils.config import ROLE_ADMIN, ROLE_PATIENT, get_admin_bootstrap_config
from utils.database import AuthorizationError, HealthMateDB

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_MIN_PASSWORD_LEN = 8
_MAX_LOGIN_ATTEMPTS = 5
_LOCKOUT_MINUTES = 15
_COMMON_PASSWORDS: frozenset[str] = frozenset(
    {
        "password",
        "password1",
        "password123",
        "12345678",
        "123456789",
        "1234567890",
        "qwerty123",
        "qwertyuiop",
        "admin123",
        "admin1234",
        "welcome1",
        "welcome123",
        "letmein1",
        "letmein123",
        "iloveyou1",
        "abc12345",
        "changeme1",
        "health123",
        "passw0rd",
    }
)
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


def validate_email(email: str) -> bool:
    """Return True if ``email`` looks like a valid email address."""
    return bool(email and _EMAIL_RE.fullmatch(email.strip()))


def validate_password_policy(password: str) -> list[str]:
    """Validate password strength (min 8 chars, letter + digit, not common)."""
    errors: list[str] = []
    if not password:
        return ["Password is required."]
    if len(password) < _MIN_PASSWORD_LEN:
        errors.append(f"Password must be at least {_MIN_PASSWORD_LEN} characters long.")
    if not re.search(r"[A-Za-z]", password):
        errors.append("Password must include at least one letter.")
    if not re.search(r"\d", password):
        errors.append("Password must include at least one number.")
    if password.strip().lower() in _COMMON_PASSWORDS:
        errors.append("Please choose a stronger, less common password.")
    return errors


def hash_password(password: str) -> str:
    """Hash a plaintext password using salted ``scrypt`` (Python stdlib)."""
    if not password:
        raise ValueError("Password cannot be empty.")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored ``scrypt`` hash in constant time."""
    if not password or not stored_hash:
        return False
    try:
        scheme, n_str, r_str, p_str, salt_hex, expected_hex = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
        computed = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_str),
            r=int(r_str),
            p=int(p_str),
        )
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


def validate_registration_fields(
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> list[str]:
    """Validate public patient registration fields."""
    errors: list[str] = []
    if not full_name or not full_name.strip():
        errors.append("Full name is required.")
    elif len(full_name.strip()) < 2:
        errors.append("Full name must be at least 2 characters long.")
    if not email or not email.strip():
        errors.append("Email address is required.")
    elif not validate_email(email):
        errors.append("Please enter a valid email address.")
    errors.extend(validate_password_policy(password))
    if not confirm_password:
        errors.append("Please confirm your password.")
    elif password and password != confirm_password:
        errors.append("Password and confirm password do not match.")
    return errors


def register_patient(
    db: HealthMateDB,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> tuple[bool, list[str], dict[str, Any] | None]:
    """Register a new PATIENT account. Public registration can never create ADMIN."""
    errors = validate_registration_fields(full_name, email, password, confirm_password)
    if errors:
        return False, errors, None

    clean_email = email.strip().lower()
    if db.get_user_by_email(clean_email) is not None:
        return False, ["An account with this email address already exists."], None

    pw_hash = hash_password(password)
    try:
        user_id = db.create_patient(
            full_name=full_name.strip(),
            email=clean_email,
            password_hash=pw_hash,
        )
    except sqlite3.IntegrityError:
        return False, ["An account with this email address already exists."], None

    return True, [], db.get_user_public(user_id)


def authenticate_user(
    db: HealthMateDB,
    email: str,
    password: str,
) -> tuple[bool, str, str | None, dict[str, Any] | None]:
    """Verify credentials against SQLite with rate limiting and auto role detection.

    Returns ``(ok, message, session_token, public_user)``.
    """
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return False, "Please enter both your email address and password.", None, None

    if db.is_login_locked(clean_email):
        return (
            False,
            "Too many failed login attempts. Please try again later.",
            None,
            None,
        )

    user = db.get_user_by_email(clean_email)
    if user is None or not verify_password(password, user["password_hash"]):
        now_locked = db.record_failed_login(
            clean_email,
            max_attempts=_MAX_LOGIN_ATTEMPTS,
            lockout_minutes=_LOCKOUT_MINUTES,
        )
        if now_locked:
            return (
                False,
                "Invalid email address or password. Too many failed login attempts — please try again later.",
                None,
                None,
            )
        return False, "Invalid email address or password.", None, None

    db.clear_failed_logins(clean_email)
    raw_token = db.create_session(int(user["id"]))
    public_user = {
        "id": int(user["id"]),
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "created_at": user["created_at"],
    }
    return True, "Login successful.", raw_token, public_user


def get_current_user(db: HealthMateDB, raw_token: str | None) -> dict[str, Any] | None:
    """Re-verify the session token against the database and return the live user."""
    return db.get_authenticated_user(raw_token)


def require_authenticated_user(db: HealthMateDB, raw_token: str | None) -> dict[str, Any]:
    """Return the authenticated user or raise AuthorizationError."""
    user = get_current_user(db, raw_token)
    if user is None:
        raise AuthorizationError("Authentication is required to access this page.")
    return user


def require_role(
    db: HealthMateDB,
    raw_token: str | None,
    required_role: str,
) -> dict[str, Any]:
    """Verify both authentication and exact DB-stored role on protected operations."""
    user = require_authenticated_user(db, raw_token)
    if user["role"] != required_role:
        raise AuthorizationError("You do not have permission to access this resource.")
    return user


def get_redirect_page_for_role(role: str) -> str:
    """Return the dashboard route corresponding to the backend-verified role."""
    if role == ROLE_ADMIN:
        return "admin_overview"
    if role == ROLE_PATIENT:
        return "patient_dashboard"
    raise AuthorizationError("Unrecognized account role.")


def update_profile(
    db: HealthMateDB,
    raw_token: str | None,
    full_name: str,
    email: str,
) -> tuple[bool, list[str], dict[str, Any] | None]:
    """Update the currently authenticated user's profile after validation."""
    user = require_authenticated_user(db, raw_token)
    errors: list[str] = []
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    if len(clean_name) < 2:
        errors.append("Full name must be at least 2 characters long.")
    if not validate_email(clean_email):
        errors.append("Please enter a valid email address.")
    if errors:
        return False, errors, None

    existing = db.get_user_by_email(clean_email)
    if existing is not None and int(existing["id"]) != int(user["id"]):
        return False, ["That email address is already in use by another account."], None

    try:
        updated = db.update_user_profile(int(user["id"]), clean_name, clean_email)
    except sqlite3.IntegrityError:
        return False, ["That email address is already in use by another account."], None

    return True, [], updated


def bootstrap_admin_from_env(db: HealthMateDB) -> bool:
    """Initialize an admin account only if protected env variables are configured.

    Never hardcodes credentials and never logs passwords.
    """
    cfg = get_admin_bootstrap_config()
    if cfg is None:
        return False
    if not validate_email(cfg["email"]) or len(cfg["password"]) < _MIN_PASSWORD_LEN:
        return False
    existing = db.get_user_by_email(cfg["email"])
    if existing is not None and existing["role"] != ROLE_ADMIN:
        return False
    pw_hash = hash_password(cfg["password"])
    db.ensure_admin(
        full_name=cfg["full_name"],
        email=cfg["email"],
        password_hash=pw_hash,
        update_password=False,
    )
    return True
