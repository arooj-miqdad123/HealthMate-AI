"""Tests for SQLite persistence, admin statistics, filters, and analytics."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from utils.auth import hash_password, register_patient
from utils.config import ROLE_ADMIN, ROLE_PATIENT
from utils.database import HealthMateDB


def _sample_report(name: str, category: str, symptoms: list[str], date_iso: str) -> dict:
    return {
        "assessment_date": date_iso,
        "patient_information": {
            "patient_name": name,
            "age": 30,
            "symptoms": symptoms,
            "symptoms_summary": ", ".join(s.title() for s in symptoms),
            "duration": "2 days",
            "additional_information": "None provided",
        },
        "health_assessment": {
            "urgency_category": category,
            "summary": "Summary",
            "explanation": "Explanation",
            "warning_signs": [],
        },
        "recommended_action": "Follow advice.",
        "healthcare_guidance": {
            "overview": "Overview",
            "precautions_and_self_care": ["Rest"],
            "warning_signs_to_watch": "Seek care if worse.",
            "next_steps": "See a clinician.",
        },
        "medical_disclaimer": "Educational only.",
    }


def test_persistence_stats_filters_and_analytics(tmp_path: Path):
    db_file = tmp_path / "persist.db"
    db = HealthMateDB(db_file)

    _, _, p1 = register_patient(db, "Zara Khan", "zara@example.com", "ZaraSecure99!", "ZaraSecure99!")
    _, _, p2 = register_patient(db, "Omar Ali", "omar@example.com", "OmarSecure99!", "OmarSecure99!")
    assert p1 and p2
    db.ensure_admin("Admin", "admin@example.com", hash_password("AdminPass123!"))

    # Record visits (3 visits from 2 distinct visitor IDs)
    db.record_visit("visitor-a", "2026-12-19T08:00:00+00:00")
    db.record_visit("visitor-a", "2026-12-19T09:00:00+00:00")
    db.record_visit("visitor-b", "2026-12-18T12:00:00+00:00")

    # Seed assessments across dates & urgencies
    db.save_assessment(
        user_id=p1["id"],
        patient_name="Zara Khan",
        age=24,
        symptoms=["severe difficulty breathing"],
        duration="Started recently",
        additional_information="",
        urgency_category="EMERGENCY",
        unified_report=_sample_report(
            "Zara Khan", "EMERGENCY", ["severe difficulty breathing"], "2026-12-19T10:00:00+00:00"
        ),
        created_at="2026-12-19T10:00:00+00:00",
    )
    db.save_assessment(
        user_id=p1["id"],
        patient_name="Zara Khan",
        age=24,
        symptoms=["persistent fever"],
        duration="4 days",
        additional_information="",
        urgency_category="NEEDS MEDICAL CONSULTATION",
        unified_report=_sample_report(
            "Zara Khan", "NEEDS MEDICAL CONSULTATION", ["persistent fever"], "2026-12-16T10:00:00+00:00"
        ),
        created_at="2026-12-16T10:00:00+00:00",
    )
    db.save_assessment(
        user_id=p2["id"],
        patient_name="Omar Ali",
        age=29,
        symptoms=["mild headache"],
        duration="1 day",
        additional_information="",
        urgency_category="GENERAL GUIDANCE",
        unified_report=_sample_report(
            "Omar Ali", "GENERAL GUIDANCE", ["mild headache"], "2026-11-20T10:00:00+00:00"
        ),
        created_at="2026-11-20T10:00:00+00:00",
    )

    # Re-open from disk to confirm true persistence
    reopened = HealthMateDB(db_file)
    ref_now = datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc)
    stats = reopened.get_admin_overview_stats(ROLE_ADMIN, now=ref_now)
    assert stats["total_patients"] == 2
    assert stats["total_assessments"] == 3
    assert stats["today_assessments"] == 1
    assert stats["week_assessments"] == 2
    assert stats["month_assessments"] == 2
    assert stats["emergency_assessments"] == 1
    assert stats["consultation_assessments"] == 1
    assert stats["general_assessments"] == 1
    assert stats["total_visits"] == 3
    assert stats["unique_visitors"] == 2

    # Patient search never exposes password_hash
    found_patients = reopened.list_patients(ROLE_ADMIN, search="zara")
    assert len(found_patients) == 1
    assert found_patients[0]["email"] == "zara@example.com"
    assert found_patients[0]["total_assessments"] == 2
    assert "password_hash" not in found_patients[0]

    # Filters work accurately
    emg_only = reopened.list_all_assessments(ROLE_ADMIN, urgency_filter="EMERGENCY")
    assert len(emg_only) == 1 and emg_only[0]["patient_name"] == "Zara Khan"

    dec_only = reopened.list_all_assessments(
        ROLE_ADMIN, start_date="2026-12-01", end_date="2026-12-31"
    )
    assert len(dec_only) == 2

    omar_only = reopened.list_all_assessments(ROLE_ADMIN, search="omar@example.com")
    assert len(omar_only) == 1 and omar_only[0]["patient_name"] == "Omar Ali"

    # Analytics derived directly from DB
    analytics = reopened.get_analytics_data(ROLE_ADMIN)
    assert sum(x["count"] for x in analytics["urgency_distribution"]) == 3
    assert len(analytics["daily_assessments"]) == 3
    assert len(analytics["monthly_assessments"]) == 2
    assert sum(x["registrations"] for x in analytics["patient_registrations"]) == 2

    # Account deletion cascades assessments
    assert reopened.delete_patient_account(p1["id"]) is True
    assert reopened.list_patient_assessments(p1["id"]) == []
    assert len(reopened.list_all_assessments(ROLE_ADMIN)) == 1
