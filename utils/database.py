"""SQLite persistence layer for HealthMate AI.

Uses Python's built-in ``sqlite3`` module with parameterized queries, foreign
key enforcement, non-destructive schema creation, and defense-in-depth role
and ownership checks on every protected query.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from utils.config import ROLE_ADMIN, ROLE_PATIENT, get_database_path

VALID_ROLES = {ROLE_ADMIN, ROLE_PATIENT}
VALID_URGENCIES = {
    "EMERGENCY",
    "NEEDS MEDICAL CONSULTATION",
    "GENERAL GUIDANCE",
}


class AuthorizationError(PermissionError):
    """Raised when a user attempts an unauthorized database operation."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class HealthMateDB:
    """Manages SQLite storage for users, sessions, assessments, and visits."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_database_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        """Create required tables non-destructively if they do not exist."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('ADMIN', 'PATIENT')),
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS assessments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    patient_name TEXT NOT NULL,
                    age INTEGER NOT NULL CHECK(age >= 0 AND age <= 120),
                    symptoms_json TEXT NOT NULL,
                    duration TEXT NOT NULL,
                    additional_information TEXT NOT NULL DEFAULT '',
                    urgency_category TEXT NOT NULL CHECK(
                        urgency_category IN (
                            'EMERGENCY',
                            'NEEDS MEDICAL CONSULTATION',
                            'GENERAL GUIDANCE'
                        )
                    ),
                    unified_report_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS visits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    visitor_hash TEXT NOT NULL,
                    visited_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS login_attempts (
                    email TEXT PRIMARY KEY COLLATE NOCASE,
                    failed_count INTEGER NOT NULL DEFAULT 0,
                    locked_until TEXT,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_assessments_user_id
                    ON assessments(user_id);
                CREATE INDEX IF NOT EXISTS idx_assessments_created_at
                    ON assessments(created_at);
                CREATE INDEX IF NOT EXISTS idx_assessments_urgency
                    ON assessments(urgency_category);
                CREATE INDEX IF NOT EXISTS idx_sessions_user_id
                    ON sessions(user_id);
                CREATE INDEX IF NOT EXISTS idx_visits_visitor_hash
                    ON visits(visitor_hash);
                """
            )

    # ------------------------------------------------------------------
    # Users & Account Management
    # ------------------------------------------------------------------

    def create_patient(
        self,
        full_name: str,
        email: str,
        password_hash: str,
        created_at: str | None = None,
    ) -> int:
        """Create a PATIENT user account. Public registration never creates ADMIN."""
        clean_name = full_name.strip()
        clean_email = email.strip().lower()
        timestamp = created_at or _to_iso(_utc_now())
        if not clean_name or not clean_email or not password_hash:
            raise ValueError("Full name, email, and password hash are required.")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_name, clean_email, password_hash, ROLE_PATIENT, timestamp),
            )
            return int(cur.lastrowid)

    def ensure_admin(
        self,
        full_name: str,
        email: str,
        password_hash: str,
        update_password: bool = False,
    ) -> int:
        """Backend-only helper to initialize an ADMIN account securely.

        Refuses to promote an existing PATIENT account silently.
        """
        clean_name = full_name.strip()
        clean_email = email.strip().lower()
        if not clean_name or not clean_email or not password_hash:
            raise ValueError("Admin name, email, and password hash are required.")
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, role FROM users WHERE email = ?",
                (clean_email,),
            ).fetchone()
            if existing is not None:
                if existing["role"] != ROLE_ADMIN:
                    raise ValueError(
                        "An account with this email already exists with a non-admin role."
                    )
                if update_password:
                    conn.execute(
                        "UPDATE users SET full_name = ?, password_hash = ? WHERE id = ?",
                        (clean_name, password_hash, int(existing["id"])),
                    )
                return int(existing["id"])
            cur = conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_name, clean_email, password_hash, ROLE_ADMIN, _to_iso(_utc_now())),
            )
            return int(cur.lastrowid)

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        """Internal auth lookup returning user record including password_hash."""
        clean_email = email.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, full_name, email, password_hash, role, created_at
                FROM users
                WHERE email = ?
                """,
                (clean_email,),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_user_public(self, user_id: int) -> dict[str, Any] | None:
        """Return public account fields (never password_hash)."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, full_name, email, role, created_at
                FROM users
                WHERE id = ?
                """,
                (int(user_id),),
            ).fetchone()
        return dict(row) if row is not None else None

    def update_user_profile(
        self,
        user_id: int,
        full_name: str,
        email: str,
    ) -> dict[str, Any]:
        """Update name and email for an authenticated user."""
        clean_name = full_name.strip()
        clean_email = email.strip().lower()
        if not clean_name or not clean_email:
            raise ValueError("Full name and email address are required.")
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET full_name = ?, email = ? WHERE id = ?",
                (clean_name, clean_email, int(user_id)),
            )
            row = conn.execute(
                "SELECT id, full_name, email, role, created_at FROM users WHERE id = ?",
                (int(user_id),),
            ).fetchone()
        if row is None:
            raise ValueError("Account not found.")
        return dict(row)

    def delete_patient_account(self, user_id: int) -> bool:
        """Delete a PATIENT account and cascade-delete its assessments and sessions."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT role FROM users WHERE id = ?",
                (int(user_id),),
            ).fetchone()
            if row is None:
                return False
            if row["role"] != ROLE_PATIENT:
                raise AuthorizationError(
                    "Administrator accounts cannot be deleted through patient self-service."
                )
            cur = conn.execute("DELETE FROM users WHERE id = ?", (int(user_id),))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def create_session(self, user_id: int, ttl_hours: int = 24) -> str:
        """Create a persisted session token and return the raw token."""
        raw_token = secrets.token_urlsafe(32)
        now = _utc_now()
        expires = now + timedelta(hours=ttl_hours)
        with self._connect() as conn:
            # Prune expired sessions opportunistically.
            conn.execute(
                "DELETE FROM sessions WHERE expires_at <= ?",
                (_to_iso(now),),
            )
            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (_hash_token(raw_token), int(user_id), _to_iso(now), _to_iso(expires)),
            )
        return raw_token

    def get_authenticated_user(self, raw_token: str | None) -> dict[str, Any] | None:
        """Validate a session token against SQLite and return the live user record."""
        if not raw_token or not isinstance(raw_token, str):
            return None
        now_iso = _to_iso(_utc_now())
        token_hash = _hash_token(raw_token)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.id, u.full_name, u.email, u.role, u.created_at, s.expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            if row["expires_at"] <= now_iso:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                return None
        return {
            "id": int(row["id"]),
            "full_name": row["full_name"],
            "email": row["email"],
            "role": row["role"],
            "created_at": row["created_at"],
        }

    def revoke_session(self, raw_token: str | None) -> None:
        """Delete a single session token on logout."""
        if not raw_token:
            return
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?",
                (_hash_token(raw_token),),
            )

    # ------------------------------------------------------------------
    # Login Rate Limiting
    # ------------------------------------------------------------------

    def is_login_locked(self, email: str, now: datetime | None = None) -> bool:
        """Return True if ``email`` is currently locked out after repeated failures."""
        clean_email = (email or "").strip().lower()
        if not clean_email:
            return False
        ref = (now or _utc_now()).astimezone(timezone.utc)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT locked_until FROM login_attempts WHERE email = ?",
                (clean_email,),
            ).fetchone()
            if row is None or not row["locked_until"]:
                return False
            locked_until = _parse_iso(row["locked_until"])
            if locked_until > ref:
                return True
            # Lockout expired — reset counter cleanly.
            conn.execute("DELETE FROM login_attempts WHERE email = ?", (clean_email,))
            return False

    def record_failed_login(
        self,
        email: str,
        max_attempts: int = 5,
        lockout_minutes: int = 15,
        now: datetime | None = None,
    ) -> bool:
        """Increment failed login attempts for ``email``. Returns True if now locked."""
        clean_email = (email or "").strip().lower()
        if not clean_email:
            return False
        ref = (now or _utc_now()).astimezone(timezone.utc)
        now_iso = _to_iso(ref)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT failed_count, locked_until FROM login_attempts WHERE email = ?",
                (clean_email,),
            ).fetchone()
            if row is None:
                count = 1
            else:
                # Reset if previous lockout already expired.
                if row["locked_until"] and _parse_iso(row["locked_until"]) <= ref:
                    count = 1
                else:
                    count = int(row["failed_count"]) + 1
            locked_until = (
                _to_iso(ref + timedelta(minutes=lockout_minutes))
                if count >= max_attempts
                else None
            )
            conn.execute(
                """
                INSERT INTO login_attempts (email, failed_count, locked_until, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(email) DO UPDATE SET
                    failed_count = excluded.failed_count,
                    locked_until = excluded.locked_until,
                    updated_at = excluded.updated_at
                """,
                (clean_email, count, locked_until, now_iso),
            )
            return locked_until is not None

    def clear_failed_logins(self, email: str) -> None:
        """Clear failed login tracking after a successful sign-in."""
        clean_email = (email or "").strip().lower()
        if not clean_email:
            return
        with self._connect() as conn:
            conn.execute("DELETE FROM login_attempts WHERE email = ?", (clean_email,))

    # ------------------------------------------------------------------
    # Assessments (Ownership & Role Enforced)
    # ------------------------------------------------------------------

    def save_assessment(
        self,
        user_id: int,
        patient_name: str,
        age: int,
        symptoms: list[str],
        duration: str,
        additional_information: str,
        urgency_category: str,
        unified_report: dict[str, Any],
        created_at: str | None = None,
    ) -> int:
        """Persist a unified patient-facing assessment report."""
        if urgency_category not in VALID_URGENCIES:
            raise ValueError(f"Unsupported urgency category: {urgency_category}")
        timestamp = created_at or _to_iso(_utc_now())
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO assessments (
                    user_id,
                    patient_name,
                    age,
                    symptoms_json,
                    duration,
                    additional_information,
                    urgency_category,
                    unified_report_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(user_id),
                    patient_name.strip(),
                    int(age),
                    json.dumps(list(symptoms)),
                    duration.strip(),
                    additional_information.strip(),
                    urgency_category,
                    json.dumps(unified_report),
                    timestamp,
                ),
            )
            return int(cur.lastrowid)

    @staticmethod
    def _row_to_assessment(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "user_id": int(row["user_id"]),
            "patient_name": row["patient_name"],
            "patient_email": row["patient_email"] if "patient_email" in row.keys() else "",
            "age": int(row["age"]),
            "symptoms": json.loads(row["symptoms_json"]),
            "duration": row["duration"],
            "additional_information": row["additional_information"],
            "urgency_category": row["urgency_category"],
            "unified_report": json.loads(row["unified_report_json"]),
            "created_at": row["created_at"],
        }

    def list_patient_assessments(self, user_id: int) -> list[dict[str, Any]]:
        """Return assessments owned strictly by ``user_id`` (newest first)."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT a.*, u.email AS patient_email
                FROM assessments a
                JOIN users u ON u.id = a.user_id
                WHERE a.user_id = ?
                ORDER BY a.created_at DESC, a.id DESC
                """,
                (int(user_id),),
            ).fetchall()
        return [self._row_to_assessment(r) for r in rows]

    def get_assessment_for_user(
        self,
        assessment_id: int,
        requesting_user_id: int,
        requesting_role: str,
    ) -> dict[str, Any] | None:
        """Fetch an assessment only if the requester is its owner or an ADMIN."""
        if requesting_role not in VALID_ROLES:
            raise AuthorizationError("Invalid user role.")
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT a.*, u.email AS patient_email
                FROM assessments a
                JOIN users u ON u.id = a.user_id
                WHERE a.id = ?
                """,
                (int(assessment_id),),
            ).fetchone()
        if row is None:
            return None
        if requesting_role != ROLE_ADMIN and int(row["user_id"]) != int(requesting_user_id):
            raise AuthorizationError("You are not authorized to access this assessment.")
        return self._row_to_assessment(row)

    def delete_assessment_for_user(
        self,
        assessment_id: int,
        requesting_user_id: int,
        requesting_role: str,
    ) -> bool:
        """Delete an assessment owned by the requesting user (patients only own records)."""
        if requesting_role not in VALID_ROLES:
            raise AuthorizationError("Invalid user role.")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT user_id FROM assessments WHERE id = ?",
                (int(assessment_id),),
            ).fetchone()
            if row is None:
                return False
            if int(row["user_id"]) != int(requesting_user_id) and requesting_role != ROLE_ADMIN:
                raise AuthorizationError("You are not authorized to delete this assessment.")
            cur = conn.execute(
                "DELETE FROM assessments WHERE id = ?",
                (int(assessment_id),),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Privacy-Conscious Visitor Tracking
    # ------------------------------------------------------------------

    def record_visit(self, visitor_id: str, visited_at: str | None = None) -> None:
        """Record a minimal, non-identifying visit using a SHA-256 token hash."""
        if not visitor_id:
            return
        timestamp = visited_at or _to_iso(_utc_now())
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO visits (visitor_hash, visited_at) VALUES (?, ?)",
                (_hash_token(visitor_id), timestamp),
            )

    # ------------------------------------------------------------------
    # Admin Queries (Strictly ADMIN Only)
    # ------------------------------------------------------------------

    @staticmethod
    def _require_admin(requesting_role: str) -> None:
        if requesting_role != ROLE_ADMIN:
            raise AuthorizationError("Administrator access is required.")

    def list_patients(
        self,
        requesting_role: str,
        search: str = "",
    ) -> list[dict[str, Any]]:
        """List registered patients with assessment counts (no passwords/hashes)."""
        self._require_admin(requesting_role)
        query = """
            SELECT
                u.id,
                u.full_name,
                u.email,
                u.created_at,
                COUNT(a.id) AS total_assessments,
                MAX(a.created_at) AS latest_assessment_at
            FROM users u
            LEFT JOIN assessments a ON a.user_id = u.id
            WHERE u.role = ?
        """
        params: list[Any] = [ROLE_PATIENT]
        term = search.strip()
        if term:
            like = f"%{term}%"
            query += " AND (u.full_name LIKE ? COLLATE NOCASE OR u.email LIKE ? COLLATE NOCASE)"
            params.extend([like, like])
        query += " GROUP BY u.id ORDER BY u.created_at DESC, u.id DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": int(r["id"]),
                "full_name": r["full_name"],
                "email": r["email"],
                "created_at": r["created_at"],
                "total_assessments": int(r["total_assessments"]),
                "latest_assessment_at": r["latest_assessment_at"],
            }
            for r in rows
        ]

    def get_patient_detail(
        self,
        requesting_role: str,
        patient_id: int,
    ) -> dict[str, Any] | None:
        """Return a patient's safe profile and assessment history for admins."""
        self._require_admin(requesting_role)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, full_name, email, role, created_at
                FROM users
                WHERE id = ? AND role = ?
                """,
                (int(patient_id), ROLE_PATIENT),
            ).fetchone()
        if row is None:
            return None
        assessments = self.list_patient_assessments(int(patient_id))
        return {
            "id": int(row["id"]),
            "full_name": row["full_name"],
            "email": row["email"],
            "created_at": row["created_at"],
            "total_assessments": len(assessments),
            "latest_assessment_at": assessments[0]["created_at"] if assessments else None,
            "assessments": assessments,
        }

    def list_all_assessments(
        self,
        requesting_role: str,
        urgency_filter: str | None = None,
        search: str = "",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """List authorized assessment records across patients with filters."""
        self._require_admin(requesting_role)
        query = """
            SELECT a.*, u.email AS patient_email
            FROM assessments a
            JOIN users u ON u.id = a.user_id
            WHERE 1=1
        """
        params: list[Any] = []
        if urgency_filter and urgency_filter in VALID_URGENCIES:
            query += " AND a.urgency_category = ?"
            params.append(urgency_filter)
        term = search.strip()
        if term:
            like = f"%{term}%"
            query += (
                " AND (a.patient_name LIKE ? COLLATE NOCASE "
                "OR u.email LIKE ? COLLATE NOCASE "
                "OR a.symptoms_json LIKE ? COLLATE NOCASE)"
            )
            params.extend([like, like, like])
        if start_date:
            query += " AND substr(a.created_at, 1, 10) >= ?"
            params.append(start_date)
        if end_date:
            query += " AND substr(a.created_at, 1, 10) <= ?"
            params.append(end_date)
        query += " ORDER BY a.created_at DESC, a.id DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_assessment(r) for r in rows]

    def get_admin_overview_stats(
        self,
        requesting_role: str,
        now: datetime | None = None,
    ) -> dict[str, int]:
        """Compute live, database-driven statistics for the Admin Overview."""
        self._require_admin(requesting_role)
        ref = (now or _utc_now()).astimezone(timezone.utc)
        today_str = ref.date().isoformat()
        week_start = (ref - timedelta(days=6)).date().isoformat()
        month_start = ref.date().replace(day=1).isoformat()
        reg_30d_start = (ref - timedelta(days=29)).date().isoformat()

        with self._connect() as conn:
            total_patients = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = ?", (ROLE_PATIENT,)
            ).fetchone()[0]
            new_regs_today = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = ? AND substr(created_at, 1, 10) = ?",
                (ROLE_PATIENT, today_str),
            ).fetchone()[0]
            new_regs_week = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = ? AND substr(created_at, 1, 10) >= ?",
                (ROLE_PATIENT, week_start),
            ).fetchone()[0]
            new_regs_month = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = ? AND substr(created_at, 1, 10) >= ?",
                (ROLE_PATIENT, reg_30d_start),
            ).fetchone()[0]

            total_assessments = conn.execute("SELECT COUNT(*) FROM assessments").fetchone()[0]
            today_assessments = conn.execute(
                "SELECT COUNT(*) FROM assessments WHERE substr(created_at, 1, 10) = ?",
                (today_str,),
            ).fetchone()[0]
            week_assessments = conn.execute(
                "SELECT COUNT(*) FROM assessments WHERE substr(created_at, 1, 10) >= ?",
                (week_start,),
            ).fetchone()[0]
            month_assessments = conn.execute(
                "SELECT COUNT(*) FROM assessments WHERE substr(created_at, 1, 10) >= ?",
                (month_start,),
            ).fetchone()[0]

            emergency_count = conn.execute(
                "SELECT COUNT(*) FROM assessments WHERE urgency_category = 'EMERGENCY'"
            ).fetchone()[0]
            consultation_count = conn.execute(
                "SELECT COUNT(*) FROM assessments WHERE urgency_category = 'NEEDS MEDICAL CONSULTATION'"
            ).fetchone()[0]
            general_count = conn.execute(
                "SELECT COUNT(*) FROM assessments WHERE urgency_category = 'GENERAL GUIDANCE'"
            ).fetchone()[0]

            total_visits = conn.execute("SELECT COUNT(*) FROM visits").fetchone()[0]
            unique_visitors = conn.execute(
                "SELECT COUNT(DISTINCT visitor_hash) FROM visits"
            ).fetchone()[0]

        return {
            "total_patients": int(total_patients),
            "new_registrations_today": int(new_regs_today),
            "new_registrations_week": int(new_regs_week),
            "new_registrations_month": int(new_regs_month),
            "total_assessments": int(total_assessments),
            "today_assessments": int(today_assessments),
            "week_assessments": int(week_assessments),
            "month_assessments": int(month_assessments),
            "emergency_assessments": int(emergency_count),
            "consultation_assessments": int(consultation_count),
            "general_assessments": int(general_count),
            "total_visits": int(total_visits),
            "unique_visitors": int(unique_visitors),
        }

    def get_analytics_data(self, requesting_role: str) -> dict[str, Any]:
        """Return real time-series and distribution data derived strictly from SQLite."""
        self._require_admin(requesting_role)
        with self._connect() as conn:
            assessment_rows = conn.execute(
                "SELECT urgency_category, created_at FROM assessments ORDER BY created_at ASC"
            ).fetchall()
            user_rows = conn.execute(
                "SELECT created_at FROM users WHERE role = ? ORDER BY created_at ASC",
                (ROLE_PATIENT,),
            ).fetchall()

        daily_counts: Counter[str] = Counter()
        weekly_counts: Counter[str] = Counter()
        monthly_counts: Counter[str] = Counter()
        urgency_counts: Counter[str] = Counter({
            "EMERGENCY": 0,
            "NEEDS MEDICAL CONSULTATION": 0,
            "GENERAL GUIDANCE": 0,
        })

        for row in assessment_rows:
            dt = _parse_iso(row["created_at"])
            daily_counts[dt.date().isoformat()] += 1
            iso_year, iso_week, _ = dt.isocalendar()
            weekly_counts[f"{iso_year}-W{iso_week:02d}"] += 1
            monthly_counts[dt.strftime("%Y-%m")] += 1
            urgency_counts[row["urgency_category"]] += 1

        reg_daily: Counter[str] = Counter()
        for row in user_rows:
            dt = _parse_iso(row["created_at"])
            reg_daily[dt.date().isoformat()] += 1

        return {
            "daily_assessments": [
                {"date": k, "assessments": v} for k, v in sorted(daily_counts.items())
            ],
            "weekly_assessments": [
                {"week": k, "assessments": v} for k, v in sorted(weekly_counts.items())
            ],
            "monthly_assessments": [
                {"month": k, "assessments": v} for k, v in sorted(monthly_counts.items())
            ],
            "urgency_distribution": [
                {"category": k, "count": v}
                for k, v in [
                    ("EMERGENCY", urgency_counts["EMERGENCY"]),
                    ("NEEDS MEDICAL CONSULTATION", urgency_counts["NEEDS MEDICAL CONSULTATION"]),
                    ("GENERAL GUIDANCE", urgency_counts["GENERAL GUIDANCE"]),
                ]
            ],
            "patient_registrations": [
                {"date": k, "registrations": v} for k, v in sorted(reg_daily.items())
            ],
        }
