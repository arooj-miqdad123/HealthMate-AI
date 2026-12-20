"""Tests for unified report privacy, PDF generation, and Streamlit UI routing."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from streamlit.testing.v1 import AppTest

from agents.guidance_agent import HealthcareGuidanceAgent
from orchestrator import HealthMateOrchestrator
from utils.auth import authenticate_user, hash_password, register_patient
from utils.database import HealthMateDB
from utils.pdf_report import generate_report_pdf
from utils.report import build_unified_report

BANNED_PATIENT_TERMS = (
    "gemini",
    "ai generated",
    "powered by google",
    "api configured",
    "api connected",
    "api status",
    "built-in response",
    "fallback response",
    "response source",
    "model used",
    "ai provider",
    "agent 1",
    "agent 2",
    "agent 3",
    "patient information agent",
    "urgency assessment agent",
    "healthcare guidance agent",
    "orchestrator trace",
)


def _assert_no_internal_leaks(text: str) -> None:
    low = text.lower()
    for term in BANNED_PATIENT_TERMS:
        assert term not in low, f"Found forbidden internal term {term!r} in patient-facing content"


def test_unified_report_and_pdf_hide_internal_details():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "general_explanation": "Mild tiredness often follows a busy schedule.",
                "safe_recommendations": [
                    "Rest comfortably and take screen breaks.",
                    "Stay hydrated with water throughout the day.",
                ],
                "when_to_seek_care": "Speak with a doctor if symptoms continue.",
            }
        )
    )
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client, model="gemini-3.5-flash-lite")
    )
    assessment = orchestrator.run_assessment(
        age=22,
        symptoms="Mild headache and tiredness",
        duration="1 day",
        additional_information="Long study day",
    )

    report = build_unified_report(assessment, patient_name="Sara Ahmed")
    serialized = json.dumps(report)
    _assert_no_internal_leaks(serialized)

    pdf_bytes = generate_report_pdf(report, assessment_id=7)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000

    # Emergency report also hides internal AI model wording
    emg_assessment = orchestrator.run_assessment(
        age=50,
        symptoms="Severe difficulty breathing",
        duration="Just started",
    )
    assert emg_assessment.status == "emergency"
    emg_report = build_unified_report(emg_assessment, patient_name="Sara Ahmed")
    _assert_no_internal_leaks(json.dumps(emg_report))
    emg_pdf = generate_report_pdf(emg_report, assessment_id=8)
    assert emg_pdf.startswith(b"%PDF")


APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_landing_and_common_login_ui(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "ui_test.db"
    monkeypatch.setenv("HEALTHMATE_DB_PATH", str(db_path))

    # Landing page (allow extra time for cold import of pandas/altair/google-genai)
    at = AppTest.from_file(str(APP_PATH), default_timeout=45).run()
    assert not at.exception
    combined = " ".join(m.value for m in at.markdown)
    assert "Your Health, Our Priority" in combined
    _assert_no_internal_leaks(combined)
    # Confirm no blank lines or indented HTML lines that trigger Markdown code blocks
    for m in at.markdown:
        if "<div" in m.value or "<p " in m.value or "<strong>" in m.value:
            lines = m.value.splitlines()
            assert not any(l == "" for l in lines)
            assert not any(l.startswith(" ") for l in lines)

    # Common login page has NO role selection options
    at.query_params["page"] = "login"
    at.run()
    assert not at.exception
    assert len(at.selectbox) == 0
    assert len(at.radio) == 0
    login_text = " ".join(m.value for m in at.markdown).lower()
    for forbidden in (
        "login as admin",
        "login as patient",
        "admin login",
        "patient login",
        "select role",
    ):
        assert forbidden not in login_text
    _assert_no_internal_leaks(login_text)


def test_direct_url_protection_and_dashboards(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "rbac_ui.db"
    monkeypatch.setenv("HEALTHMATE_DB_PATH", str(db_path))
    db = HealthMateDB(db_path)

    register_patient(db, "Patient One", "patient@example.com", "PatientPass123", "PatientPass123")
    db.ensure_admin("Admin One", "admin@example.com", hash_password("AdminPass123!"))

    # 1. Logged-out direct access to admin page -> redirected to login
    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.query_params["page"] = "admin_overview"
    at.run()
    assert not at.exception
    assert at.query_params["page"] == "login"

    # 2. Logged-in PATIENT direct access to admin page -> blocked & redirected to patient_dashboard
    _, _, p_tok, _ = authenticate_user(db, "patient@example.com", "PatientPass123")
    at2 = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at2.session_state["session_token"] = p_tok
    at2.query_params["page"] = "admin_overview"
    at2.run()
    assert not at2.exception
    assert at2.query_params["page"] == "patient_dashboard"
    patient_text = " ".join(m.value for m in at2.markdown)
    assert "Welcome back, Patient One" in patient_text
    _assert_no_internal_leaks(patient_text)

    # Patient assessment form, history empty state, and profile
    for p_page in ("patient_assessment", "patient_history", "patient_profile"):
        at2.query_params["page"] = p_page
        at2.run()
        assert not at2.exception
        page_text = " ".join(m.value for m in at2.markdown)
        _assert_no_internal_leaks(page_text)
        if p_page == "patient_assessment":
            assert "Patient Information" in page_text
        if p_page == "patient_history":
            assert (
                "You haven't completed any health assessments yet." in page_text
                or "haven&#x27;t completed" in page_text
            )

    # 3. Logged-in ADMIN accesses all admin pages cleanly
    _, _, a_tok, _ = authenticate_user(db, "admin@example.com", "AdminPass123!")
    at3 = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at3.session_state["session_token"] = a_tok
    for a_page in (
        "admin_overview",
        "admin_patients",
        "admin_records",
        "admin_analytics",
        "admin_profile",
    ):
        at3.query_params["page"] = a_page
        at3.run()
        assert not at3.exception, f"{a_page} raised {at3.exception}"
        if a_page == "admin_overview":
            admin_text = " ".join(m.value for m in at3.markdown)
            assert "System Overview" in admin_text
            assert "Website Visitor Statistics" in admin_text
