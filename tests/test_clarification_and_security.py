"""Tests for ClarificationAgent, password policy, login lockout, and UI follow-up."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from agents.clarification_agent import ClarificationAgent
from agents.patient_agent import PatientInformationAgent
from agents.urgency_agent import UrgencyAssessmentAgent
from orchestrator import HealthMateOrchestrator
from utils.auth import authenticate_user, register_patient, validate_password_policy
from utils.database import HealthMateDB


def test_password_policy_enforces_letter_digit_and_common_check():
    assert validate_password_policy("onlyletters") != []
    assert validate_password_policy("123456789") != []
    assert validate_password_policy("password123") != []
    assert validate_password_policy("short1a") != []
    assert validate_password_policy("StrongPass9!") == []


def test_login_rate_limiting_locks_after_5_failures_and_clears(tmp_path: Path):
    db = HealthMateDB(tmp_path / "ratelimit.db")
    ok, errs, user = register_patient(
        db, "Rate User", "rate@example.com", "StrongPass9!", "StrongPass9!"
    )
    assert ok and not errs and user is not None

    for i in range(4):
        ok, msg, tok, _ = authenticate_user(db, "rate@example.com", "WrongPass1")
        assert not ok and tok is None
        assert "invalid email address or password" in msg.lower()

    # 5th failure triggers lockout
    ok, msg, tok, _ = authenticate_user(db, "rate@example.com", "WrongPass1")
    assert not ok and tok is None
    assert "too many failed login attempts" in msg.lower()
    assert db.is_login_locked("rate@example.com") is True

    # Even the RIGHT password is blocked during lockout
    ok, msg, tok, _ = authenticate_user(db, "rate@example.com", "StrongPass9!")
    assert not ok and tok is None
    assert "too many failed login attempts" in msg.lower()

    # Lockout expires after 15 minutes
    future = datetime.now(timezone.utc) + timedelta(minutes=16)
    assert db.is_login_locked("rate@example.com", now=future) is False

    # Successful login clears failed counter
    ok, _, tok, _ = authenticate_user(db, "rate@example.com", "StrongPass9!")
    assert ok and tok is not None
    assert db.is_login_locked("rate@example.com") is False

    # Non-existent email also locks out with same generic message (no enumeration)
    for _ in range(5):
        ok, msg, _, _ = authenticate_user(db, "nobody@example.com", "WrongPass1")
        assert not ok
        assert "invalid email address or password" in msg.lower()
    assert db.is_login_locked("nobody@example.com") is True


def test_clarification_agent_questions_and_emergency_skip():
    pa = PatientInformationAgent()
    ua = UrgencyAssessmentAgent()
    ca = ClarificationAgent()

    # Fever without temperature -> asks for temp
    p_fever = pa.process(age=30, symptoms="fever", duration="2 days", additional_information="")
    u_fever = ua.assess(p_fever)
    c_fever = ca.generate_questions(p_fever, u_fever)
    assert c_fever.has_questions
    assert len(c_fever.questions) <= 3
    assert any("temperature" in q.lower() for q in c_fever.questions)

    # Child without fluid/weight -> asks child question
    p_child = pa.process(age=5, symptoms="cough", duration="1 day", additional_information="")
    u_child = ua.assess(p_child)
    c_child = ca.generate_questions(p_child, u_child)
    assert any("child" in q.lower() or "fluids" in q.lower() for q in c_child.questions)

    # Emergency -> NEVER asks clarification questions
    p_emg = pa.process(age=40, symptoms="chest pain", duration="30 min", additional_information="")
    u_emg = ua.assess(p_emg)
    c_emg = ca.generate_questions(p_emg, u_emg)
    assert not c_emg.has_questions

    # Orchestrator helper skips emergencies and includes trace step when requested
    orch = HealthMateOrchestrator()
    status, _, _, clar = orch.get_clarification_questions(40, "chest pain", "30 min")
    assert status == "emergency" and not clar.has_questions

    status_gib, _, _, clar_gib = orch.get_clarification_questions(25, "asdfgh", "1 day")
    assert status_gib == "needs_clarification" and not clar_gib.has_questions

    status_ok, _, _, clar_ok = orch.get_clarification_questions(25, "headache", "1 day")
    assert status_ok == "ready" and clar_ok.has_questions

    full = orch.run_assessment(
        age=25,
        symptoms="headache",
        duration="1 day",
        include_clarification_trace=True,
    )
    assert len(full.trace) == 4
    assert full.trace[2].agent == "Clarification Agent"
