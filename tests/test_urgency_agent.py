"""Unit tests for the Urgency Assessment Agent."""

import pytest

from agents.patient_agent import PatientInformationAgent
from agents.urgency_agent import (
    EMERGENCY,
    GENERAL_GUIDANCE,
    NEEDS_MEDICAL_CONSULTATION,
    UrgencyAssessmentAgent,
)


def _make_patient(age, symptoms, duration, additional=""):
    return PatientInformationAgent().process(
        age=age,
        symptoms=symptoms,
        duration=duration,
        additional_information=additional,
    )


def test_emergency_severe_breathing_difficulty():
    patient = _make_patient(45, "Severe difficulty breathing", "Started recently")
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == EMERGENCY
    assert result.is_emergency is True
    assert any("breathing" in sign.lower() for sign in result.warning_signs)


def test_emergency_chest_pain():
    patient = _make_patient(52, "Chest pain and sweating", "30 minutes")
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == EMERGENCY
    assert result.is_emergency is True
    assert any("chest" in sign.lower() for sign in result.warning_signs)


def test_emergency_stroke_warning_signs():
    patient = _make_patient(64, "Facial drooping and slurred speech", "20 minutes")
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == EMERGENCY
    assert any("stroke" in sign.lower() for sign in result.warning_signs)


def test_emergency_other_warning_signs():
    agent = UrgencyAssessmentAgent()

    unconscious = _make_patient(30, "Person is unconscious and unresponsive", "Just now")
    assert agent.assess(unconscious).category == EMERGENCY

    bleeding = _make_patient(28, "Severe uncontrolled bleeding from arm", "10 minutes")
    assert agent.assess(bleeding).category == EMERGENCY

    allergy = _make_patient(19, "Severe allergic reaction with swelling of the throat", "5 minutes")
    assert agent.assess(allergy).category == EMERGENCY


def test_needs_medical_consultation_persistent_fever():
    patient = _make_patient(35, "Persistent fever", "4 days")
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == NEEDS_MEDICAL_CONSULTATION
    assert result.is_emergency is False
    assert len(result.warning_signs) >= 1


def test_needs_medical_consultation_prolonged_duration():
    patient = _make_patient(27, "Mild cough", "6 days")
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == NEEDS_MEDICAL_CONSULTATION
    assert any("duration" in sign.lower() for sign in result.warning_signs)


def test_general_guidance_case():
    patient = _make_patient(22, "Mild headache and tiredness", "1 day")
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == GENERAL_GUIDANCE
    assert result.is_emergency is False
    assert result.warning_signs == []


def test_multiple_symptoms_emergency_overrides_lower_urgency():
    patient = _make_patient(
        40,
        "Mild headache, persistent fever, chest pain",
        "4 days",
    )
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == EMERGENCY
    assert result.is_emergency is True
    assert any("chest" in sign.lower() for sign in result.warning_signs)


def test_negated_emergency_phrase_does_not_false_trigger():
    patient = _make_patient(
        22,
        "Mild headache and tiredness",
        "1 day",
        additional="No chest pain and no difficulty breathing",
    )
    result = UrgencyAssessmentAgent().assess(patient)

    assert result.category == GENERAL_GUIDANCE


def test_invalid_patient_record_raises_value_error():
    invalid_patient = PatientInformationAgent().process(age=None, symptoms="", duration="")
    with pytest.raises(ValueError):
        UrgencyAssessmentAgent().assess(invalid_patient)
