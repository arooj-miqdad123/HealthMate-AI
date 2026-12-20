"""Unit tests for the Healthcare Guidance Agent."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from agents.guidance_agent import HealthcareGuidanceAgent
from agents.patient_agent import PatientInformationAgent
from agents.urgency_agent import (
    GENERAL_GUIDANCE,
    NEEDS_MEDICAL_CONSULTATION,
    UrgencyAssessmentAgent,
)


def _case(age, symptoms, duration, additional=""):
    patient = PatientInformationAgent().process(
        age=age,
        symptoms=symptoms,
        duration=duration,
        additional_information=additional,
    )
    urgency = UrgencyAssessmentAgent().assess(patient)
    return patient, urgency


def test_successful_gemini_response():
    patient, urgency = _case(22, "Mild headache and tiredness", "1 day")
    assert urgency.category == GENERAL_GUIDANCE

    fake_payload = {
        "general_explanation": "Mild headache and tiredness can happen after stress or poor sleep.",
        "safe_recommendations": [
            "Rest in a quiet, comfortable room.",
            "Drink plenty of water throughout the day.",
            "Monitor whether your symptoms improve tomorrow.",
        ],
        "when_to_seek_care": "See a healthcare professional if the headache worsens or persists.",
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(fake_payload)
    )

    agent = HealthcareGuidanceAgent(client=mock_client, model="gemini-2.5-flash")
    result = agent.generate_guidance(patient, urgency)

    assert result.source == "gemini"
    assert result.model_used == "gemini-2.5-flash"
    assert "quiet" in result.safe_recommendations[0]
    mock_client.models.generate_content.assert_called_once()


def test_missing_api_key_uses_safe_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    patient, urgency = _case(22, "Mild headache and tiredness", "1 day")

    agent = HealthcareGuidanceAgent(api_key="", client=None)
    result = agent.generate_guidance(patient, urgency)

    assert result.source == "fallback"
    assert result.model_used is None
    assert len(result.safe_recommendations) >= 2
    assert "not configured" in result.note.lower()


def test_api_failure_uses_safe_fallback_without_leaking_error():
    patient, urgency = _case(35, "Persistent fever", "4 days")
    assert urgency.category == NEEDS_MEDICAL_CONSULTATION

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("SECRET_KEY_12345 failure")

    agent = HealthcareGuidanceAgent(client=mock_client)
    result = agent.generate_guidance(patient, urgency)

    assert result.source == "fallback"
    assert "SECRET_KEY_12345" not in result.note
    assert "SECRET_KEY_12345" not in result.general_explanation
    assert "healthcare professional" in result.when_to_seek_care.lower()


def test_malformed_json_response_uses_safe_fallback():
    patient, urgency = _case(22, "Mild headache", "1 day")

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text="This is not valid JSON"
    )

    agent = HealthcareGuidanceAgent(client=mock_client)
    result = agent.generate_guidance(patient, urgency)

    assert result.source == "fallback"
    assert result.safe_recommendations


def test_dosage_lines_are_filtered_from_gemini_output():
    patient, urgency = _case(22, "Mild headache", "1 day")
    fake_payload = {
        "general_explanation": "General information about mild headache.",
        "safe_recommendations": [
            "Take 500 mg ibuprofen every 6 hours.",
            "Drink water and get adequate rest.",
        ],
        "when_to_seek_care": "Consult a doctor if symptoms continue.",
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(fake_payload)
    )

    agent = HealthcareGuidanceAgent(client=mock_client)
    result = agent.generate_guidance(patient, urgency)

    assert result.source == "gemini"
    assert all("500 mg" not in rec for rec in result.safe_recommendations)
    assert any("rest" in rec.lower() for rec in result.safe_recommendations)


def test_emergency_does_not_call_gemini_or_contradict_urgency():
    patient, urgency = _case(45, "Severe difficulty breathing", "Started recently")

    mock_client = MagicMock()
    agent = HealthcareGuidanceAgent(client=mock_client)
    result = agent.generate_guidance(patient, urgency)

    mock_client.models.generate_content.assert_not_called()
    assert result.source == "emergency_protocol"
    assert "emergency" in result.when_to_seek_care.lower()
    assert "emergency" in result.general_explanation.lower()
