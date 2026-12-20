"""Tests for authentication, password security, RBAC, and admin bootstrap."""

from __future__ import annotations

from pathlib import Path

import pytest

from utils.auth import (
    authenticate_user,
    bootstrap_admin_from_env,
    get_current_user,
    get_redirect_page_for_role,
    hash_password,
    register_patient,
    require_role,
    update_profile,
    verify_password,
)
from utils.config import ROLE_ADMIN, ROLE_PATIENT
from utils.database import AuthorizationError, HealthMateDB


@pytest.fixture()
def temp_db(tmp_path: Path) -> HealthMateDB:
    return HealthMateDB(tmp_path / "test_healthmate.db")


def test_password_hashing_uses_salted_scrypt():
    h1 = hash_password("StrongPass123!")
    h2 = hash_password("StrongPass123!")
    assert h1 != h2
    assert "StrongPass123!" not in h1
    assert h1.startswith("scrypt$")
    assert verify_password("StrongPass123!", h1) is True
    assert verify_password("WrongPass!", h1) is False


def test_patient_registration_and_validation(temp_db: HealthMateDB):
    # Invalid email
    ok, errors, user = register_patient(
        temp_db, "Alice", "not-an-email", "ValidPass123", "ValidPass123"
    )
    assert not ok and user is None
    assert any("email" in e.lower() for e in errors)

    # Password mismatch
    ok, errors, user = register_patient(
        temp_db, "Alice", "alice@example.com", "ValidPass123", "Different123"
    )
    assert not ok and user is None
    assert any("match" in e.lower() for e in errors)

    # Short password
    ok, errors, user = register_patient(
        temp_db, "Alice", "alice@example.com", "short", "short"
    )
    assert not ok and user is None

    # Valid registration ALWAYS creates PATIENT
    ok, errors, user = register_patient(
        temp_db, "Alice Smith", "Alice@Example.com", "ValidPass123", "ValidPass123"
    )
    assert ok and not errors and user is not None
    assert user["role"] == ROLE_PATIENT
    assert user["email"] == "alice@example.com"
    assert "password_hash" not in user

    # Duplicate email rejected (case-insensitive)
    ok2, errors2, user2 = register_patient(
        temp_db, "Alice Duplicate", "alice@example.com", "ValidPass123", "ValidPass123"
    )
    assert not ok2 and user2 is None
    assert any("already exists" in e.lower() for e in errors2)


def test_common_login_auto_detects_role_and_redirects(temp_db: HealthMateDB):
    register_patient(temp_db, "Bob Patient", "bob@example.com", "PatientPass99", "PatientPass99")
    temp_db.ensure_admin(
        full_name="Site Admin",
        email="admin@example.com",
        password_hash=hash_password("AdminSecure99!"),
    )

    # Wrong credentials rejected
    ok, msg, tok, user = authenticate_user(temp_db, "bob@example.com", "wrong")
    assert not ok and tok is None and user is None
    assert "invalid" in msg.lower()

    # Patient login -> PATIENT -> patient_dashboard
    ok, _, p_tok, p_user = authenticate_user(temp_db, "bob@example.com", "PatientPass99")
    assert ok and p_tok and p_user is not None
    assert p_user["role"] == ROLE_PATIENT
    assert get_redirect_page_for_role(p_user["role"]) == "patient_dashboard"

    # Admin login -> ADMIN -> admin_overview
    ok, _, a_tok, a_user = authenticate_user(temp_db, "admin@example.com", "AdminSecure99!")
    assert ok and a_tok and a_user is not None
    assert a_user["role"] == ROLE_ADMIN
    assert get_redirect_page_for_role(a_user["role"]) == "admin_overview"

    # Logout revokes DB session
    temp_db.revoke_session(p_tok)
    assert get_current_user(temp_db, p_tok) is None


def test_role_based_security_and_ownership_enforcement(temp_db: HealthMateDB):
    _, _, alice = register_patient(
        temp_db, "Alice", "alice@example.com", "PassAlice123", "PassAlice123"
    )
    _, _, bob = register_patient(
        temp_db, "Bob", "bob@example.com", "PassBob12345", "PassBob12345"
    )
    temp_db.ensure_admin("Admin", "admin@example.com", hash_password("AdminPass123!"))

    assert alice is not None and bob is not None
    _, _, alice_tok, _ = authenticate_user(temp_db, "alice@example.com", "PassAlice123")
    _, _, admin_tok, admin = authenticate_user(temp_db, "admin@example.com", "AdminPass123!")
    assert admin is not None

    # Patient cannot pass require_role(ADMIN)
    with pytest.raises(AuthorizationError):
        require_role(temp_db, alice_tok, ROLE_ADMIN)

    # Admin passes require_role(ADMIN)
    assert require_role(temp_db, admin_tok, ROLE_ADMIN)["role"] == ROLE_ADMIN

    # Alice saves an assessment
    report = {
        "assessment_date": "2026-12-19T10:00:00+00:00",
        "patient_information": {
            "patient_name": "Alice",
            "age": 26,
            "symptoms": ["mild headache"],
            "symptoms_summary": "Mild Headache",
            "duration": "1 day",
            "additional_information": "None provided",
        },
        "health_assessment": {
            "urgency_category": "GENERAL GUIDANCE",
            "summary": "General guidance.",
            "explanation": "No warning signs.",
            "warning_signs": [],
        },
        "recommended_action": "Rest and monitor.",
        "healthcare_guidance": {
            "overview": "Stay hydrated.",
            "precautions_and_self_care": ["Rest"],
            "warning_signs_to_watch": "Seek care if worse.",
            "next_steps": "Consult a doctor if persistent.",
        },
        "medical_disclaimer": "Educational only.",
    }
    aid = temp_db.save_assessment(
        user_id=alice["id"],
        patient_name="Alice",
        age=26,
        symptoms=["mild headache"],
        duration="1 day",
        additional_information="",
        urgency_category="GENERAL GUIDANCE",
        unified_report=report,
    )

    # Bob CANNOT read or delete Alice's assessment
    with pytest.raises(AuthorizationError):
        temp_db.get_assessment_for_user(aid, bob["id"], ROLE_PATIENT)
    with pytest.raises(AuthorizationError):
        temp_db.delete_assessment_for_user(aid, bob["id"], ROLE_PATIENT)

    # Patient CANNOT call admin queries
    with pytest.raises(AuthorizationError):
        temp_db.list_patients(ROLE_PATIENT)
    with pytest.raises(AuthorizationError):
        temp_db.list_all_assessments(ROLE_PATIENT)
    with pytest.raises(AuthorizationError):
        temp_db.get_admin_overview_stats(ROLE_PATIENT)
    with pytest.raises(AuthorizationError):
        temp_db.get_analytics_data(ROLE_PATIENT)

    # Admin CAN read authorized assessment
    fetched = temp_db.get_assessment_for_user(aid, admin["id"], ROLE_ADMIN)
    assert fetched is not None and fetched["id"] == aid

    # Profile update preserves role (no privilege escalation)
    ok, errs, updated = update_profile(temp_db, alice_tok, "Alice Updated", "alice@example.com")
    assert ok and not errs and updated is not None
    assert updated["role"] == ROLE_PATIENT


def test_env_admin_bootstrap_does_not_promote_patient(temp_db: HealthMateDB, monkeypatch):
    register_patient(temp_db, "User", "target@example.com", "UserPass123", "UserPass123")
    monkeypatch.setenv("HEALTHMATE_ADMIN_NAME", "Admin")
    monkeypatch.setenv("HEALTHMATE_ADMIN_EMAIL", "target@example.com")
    monkeypatch.setenv("HEALTHMATE_ADMIN_PASSWORD", "StrongAdmin123!")

    created = bootstrap_admin_from_env(temp_db)
    assert created is False
    user = temp_db.get_user_by_email("target@example.com")
    assert user is not None and user["role"] == ROLE_PATIENT
