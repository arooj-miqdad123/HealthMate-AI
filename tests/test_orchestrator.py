"""Integration tests for the central HealthMateOrchestrator."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from agents.guidance_agent import HealthcareGuidanceAgent
from agents.urgency_agent import (
    EMERGENCY,
    GENERAL_GUIDANCE,
    NEEDS_MEDICAL_CONSULTATION,
)
from orchestrator import HealthMateOrchestrator


def test_orchestrator_complete_non_emergency_workflow_with_gemini():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "general_explanation": "General information about mild headache and tiredness.",
                "safe_recommendations": [
                    "Get enough rest.",
                    "Stay hydrated with water.",
                ],
                "when_to_seek_care": "Speak to a healthcare professional if symptoms worsen.",
            }
        )
    )
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client)
    )

    result = orchestrator.run_assessment(
        age=22,
        symptoms="Mild headache and tiredness",
        duration="1 day",
        additional_information="Long study day",
    )

    assert result.status == "completed"
    assert result.patient.valid is True
    assert result.urgency is not None
    assert result.urgency.category == GENERAL_GUIDANCE
    assert result.guidance is not None
    assert result.guidance.source == "gemini"
    assert len(result.trace) == 3
    mock_client.models.generate_content.assert_called_once()


def test_orchestrator_invalid_input_stops_before_urgency_and_guidance():
    mock_client = MagicMock()
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client)
    )

    result = orchestrator.run_assessment(
        age=None,
        symptoms="",
        duration="",
    )

    assert result.status == "invalid_input"
    assert result.patient.valid is False
    assert result.urgency is None
    assert result.guidance is None
    assert result.trace[0].status == "error"
    assert result.trace[1].status == "skipped"
    assert result.trace[2].status == "skipped"
    mock_client.models.generate_content.assert_not_called()


def test_orchestrator_emergency_short_circuits_and_bypasses_gemini():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = AssertionError(
        "Gemini must never be called during an emergency!"
    )
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client)
    )

    result = orchestrator.run_assessment(
        age=45,
        symptoms="Severe difficulty breathing",
        duration="Started recently",
    )

    assert result.status == "emergency"
    assert result.urgency is not None
    assert result.urgency.category == EMERGENCY
    assert result.urgency.is_emergency is True
    assert result.guidance is not None
    assert result.guidance.source == "emergency_protocol"
    assert result.trace[1].status == "emergency"
    assert result.trace[2].status == "emergency"
    mock_client.models.generate_content.assert_not_called()


def test_orchestrator_medical_consultation_with_gemini_failure_fallback():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = ConnectionError("Offline")
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client)
    )

    result = orchestrator.run_assessment(
        age=35,
        symptoms="Persistent fever",
        duration="4 days",
    )

    assert result.status == "completed"
    assert result.urgency is not None
    assert result.urgency.category == NEEDS_MEDICAL_CONSULTATION
    assert result.guidance is not None
    assert result.guidance.source == "fallback"
    assert "healthcare professional" in result.guidance.when_to_seek_care.lower()


def test_orchestrator_works_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(api_key="", client=None)
    )

    result = orchestrator.run_assessment(
        age=22,
        symptoms="Mild headache and tiredness",
        duration="1 day",
    )

    assert result.status == "completed"
    assert result.guidance is not None
    assert result.guidance.source == "fallback"
    assert result.to_dict()["status"] == "completed"
