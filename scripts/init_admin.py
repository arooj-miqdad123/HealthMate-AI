r"""Secure backend CLI to initialize or update an ADMIN account for HealthMate AI.

Usage:
    .\.venv\Scripts\python.exe scripts\init_admin.py

Reads optional HEALTHMATE_ADMIN_NAME, HEALTHMATE_ADMIN_EMAIL, and
HEALTHMATE_ADMIN_PASSWORD from environment variables; otherwise prompts
interactively with masked password input. Never logs or prints passwords.
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.auth import hash_password, validate_email
from utils.config import get_admin_bootstrap_config
from utils.database import HealthMateDB


def main() -> int:
    cfg = get_admin_bootstrap_config()
    if cfg is not None:
        full_name = cfg["full_name"]
        email = cfg["email"]
        password = cfg["password"]
        print("Using administrator configuration from environment variables.")
    else:
        print("=== HealthMate AI - Secure Administrator Initialization ===")
        full_name = input("Admin Full Name [HealthMate Administrator]: ").strip()
        if not full_name:
            full_name = "HealthMate Administrator"
        email = input("Admin Email Address: ").strip().lower()
        password = getpass.getpass("Admin Password (min 8 characters): ")
        confirm = getpass.getpass("Confirm Admin Password: ")
        if password != confirm:
            print("Error: Passwords do not match.")
            return 1

    if not validate_email(email):
        print("Error: Invalid email address.")
        return 1
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return 1

    db = HealthMateDB()
    try:
        user_id = db.ensure_admin(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            update_password=False,
        )
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1

    print(f"Administrator account is ready (User ID: {user_id}, Email: {email.strip().lower()}).")
    print("Use the standard Login page to sign in. Your role is detected automatically.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
