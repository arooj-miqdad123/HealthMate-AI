"""Comprehensive regression, safety-rule, fuzzy-matching, and escalation tests."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from agents.guidance_agent import HealthcareGuidanceAgent
from agents.patient_agent import PatientInformationAgent
from agents.urgency_agent import (
    EMERGENCY,
    GENERAL_GUIDANCE,
    NEEDS_MEDICAL_CONSULTATION,
    UrgencyAssessmentAgent,
)
from orchestrator import HealthMateOrchestrator
from utils.pdf_report import generate_report_pdf
from utils.report import build_unified_report


def _case(age, symptoms, duration, additional=""):
    patient = PatientInformationAgent().process(
        age=age,
        symptoms=symptoms,
        duration=duration,
        additional_information=additional,
    )
    urgency = UrgencyAssessmentAgent().assess(patient)
    return patient, urgency


@pytest.mark.parametrize(
    "age,symptoms,duration,note,expected",
    [
        (35, "chest pain", "1 hour", "", "EMERGENCY"),
        (35, "cant breath", "1 hour", "", "EMERGENCY"),
        (35, "chest pian", "1 hour", "", "EMERGENCY"),
        (25, "I want to kill myself", "today", "", "EMERGENCY"),
        (25, "took too many pills", "30 minutes", "", "EMERGENCY"),
        (30, "seizure, shaking uncontrollably", "5 minutes", "", "EMERGENCY"),
        (30, "head injury, vomiting, drowsy", "1 hour", "", "EMERGENCY"),
        (28, "bleeding, 7 months pregnant", "1 hour", "", "EMERGENCY"),
        (45, "sweating, shaking, confused", "30 minutes", "diabetic patient", "EMERGENCY"),
        (30, "headache", "1 day", "never had chest pain", "NOT_EMERGENCY"),
        (30, "headache", "1 day", "BP 110/70", "GENERAL GUIDANCE"),
        (55, "knee pain", "1 day", "had stroke 5 years ago", "NOT_EMERGENCY"),
        (30, "cough", "three days", "", "NEEDS MEDICAL CONSULTATION"),
        (30, "cough", "3 hours", "", "GENERAL GUIDANCE"),
        (25, "asdfgh", "1 day", "", "needs_clarification"),
        (0, "fever", "1 day", "", "AT_LEAST_CONSULTATION"),
        (80, "fever", "1 day", "", "NEEDS MEDICAL CONSULTATION"),
        (25, "runny nose, sneezing", "1 day", "", "GENERAL GUIDANCE"),
    ],
)
def test_regression_table(age, symptoms, duration, note, expected):
    orchestrator = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(api_key="", client=None)
    )
    result = orchestrator.run_assessment(
        age=age,
        symptoms=symptoms,
        duration=duration,
        additional_information=note,
    )
    if expected == "needs_clarification":
        assert result.status == "needs_clarification"
        assert result.urgency is None
        assert result.guidance is None
    elif expected == "NOT_EMERGENCY":
        assert result.urgency is not None
        assert result.urgency.category != EMERGENCY
    elif expected == "AT_LEAST_CONSULTATION":
        assert result.urgency is not None
        assert result.urgency.category in {NEEDS_MEDICAL_CONSULTATION, EMERGENCY}
    else:
        assert result.urgency is not None
        assert result.urgency.category == expected


def test_additional_emergency_and_consultation_rules():
    # Additional emergencies
    for age, sym, dur, note in [
        (30, "shortnes of breath", "30 min", ""),
        (30, "person is unconcious", "10 min", ""),
        (28, "swallowed kerosene", "10 min", ""),
        (40, "severe burns on arm", "20 min", ""),
        (32, "snake bite on leg", "15 min", ""),
        (32, "dog bite with swelling and breathless", "20 min", ""),
        (38, "worst headache of my life", "1 hour", ""),
        (50, "black tarry stools", "1 day", ""),
        (4, "diarrhea, sunken eyes, no tears", "1 day", "severe dehydration"),
        (24, "fever, stiff neck, light sensitivity", "1 day", ""),
        (58, "chest pain radiating to left arm and cold sweat", "20 min", ""),
        (60, "sudden vision loss in left eye", "10 min", ""),
        (0, "fever", "2 hours", "newborn 10 days old"),
    ]:
        _, u = _case(age, sym, dur, note)
        assert u.category == EMERGENCY, f"Expected EMERGENCY for {sym!r} ({note!r}), got {u.category}"

    # Additional consultation rules
    for age, sym, dur, note in [
        (34, "severe abdominal pain", "1 day", ""),
        (72, "high fever", "1 day", ""),
        (40, "fever and confusion", "1 day", ""),
        (26, "high fever, body pain, pain behind eyes", "2 days", ""),
        (29, "prolonged diarrhea", "2 days", ""),
        (29, "mild cough", "since last week", ""),
    ]:
        _, u = _case(age, sym, dur, note)
        assert u.category == NEEDS_MEDICAL_CONSULTATION, f"Expected CONSULTATION for {sym!r}, got {u.category}"


def test_pulse_and_bp_do_not_trigger_fever_and_clause_negation_works():
    _, u_pulse = _case(30, "headache", "1 day", "pulse 105, BP 110/70")
    assert u_pulse.category == GENERAL_GUIDANCE

    _, u_list = _case(30, "headache", "1 day", "no fever or chest pain")
    assert u_list.category == GENERAL_GUIDANCE

    # Separate clause after semicolon or "but" MUST still trigger EMERGENCY
    _, u_but = _case(30, "headache", "1 day", "no fever, but chest pain started 2 hours ago")
    assert u_but.category == EMERGENCY

    # Temperature with explicit context triggers consultation
    _, u_temp = _case(30, "feeling unwell", "1 day", "temperature 103.5 F")
    assert u_temp.category == NEEDS_MEDICAL_CONSULTATION


def test_rule_specific_emergency_guidance_and_contacts(monkeypatch):
    monkeypatch.setattr("agents.guidance_agent.MENTAL_HEALTH_HELPLINE", "")
    ga = HealthcareGuidanceAgent(api_key="", client=None)

    _, u_sh = _case(24, "want to end my life", "today")
    g_sh = ga.build_emergency_guidance(u_sh)
    assert "1122" in " ".join(g_sh.safe_recommendations)
    assert "not stay alone" in " ".join(g_sh.safe_recommendations).lower()
    assert "hurt yourself" in " ".join(g_sh.safe_recommendations).lower()

    _, u_od = _case(24, "overdose of tablets", "15 min")
    g_od = ga.build_emergency_guidance(u_od)
    assert "do not induce vomiting" in " ".join(g_od.safe_recommendations).lower()
    assert "container" in " ".join(g_od.safe_recommendations).lower()

    _, u_sz = _case(30, "seizure", "5 min")
    g_sz = ga.build_emergency_guidance(u_sz)
    assert "mouth" in " ".join(g_sz.safe_recommendations).lower()
    assert "head" in " ".join(g_sz.safe_recommendations).lower()

    # Emergency PDF includes 1122 & 115 and hides internal info
    orch = HealthMateOrchestrator(guidance_agent=ga)
    res = orch.run_assessment(30, "chest pain", "1 hour")
    rep = build_unified_report(res, patient_name="Test Patient")
    pdf_bytes = generate_report_pdf(rep, assessment_id=99)
    assert pdf_bytes.startswith(b"%PDF")
    assert "1122" in " ".join(rep["healthcare_guidance"]["precautions_and_self_care"])
    assert "115" in " ".join(rep["healthcare_guidance"]["precautions_and_self_care"])
    assert "gemini" not in json.dumps(rep).lower()


def test_gemini_safety_net_escalates_only_and_hides_source():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "general_explanation": "This could be serious.",
                "safe_recommendations": ["Rest and monitor."],
                "when_to_seek_care": "Seek urgent care immediately.",
                "possible_emergency": True,
                "emergency_reason": "Unusual severe combination.",
            }
        )
    )
    orch = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client, model="gemini-3.5-flash-lite")
    )
    result = orch.run_assessment(age=40, symptoms="unusual dizziness and weakness", duration="2 hours")
    assert result.status == "emergency"
    assert result.urgency is not None and result.urgency.category == EMERGENCY
    assert result.guidance is not None and result.guidance.source == "emergency_protocol"

    report = build_unified_report(result, patient_name="Test User")
    text = json.dumps(report).lower()
    assert "gemini" not in text
    assert "model" not in text
    assert "agent" not in text


def test_gemini_failure_keeps_rule_result():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("Network error")
    orch = HealthMateOrchestrator(
        guidance_agent=HealthcareGuidanceAgent(client=mock_client)
    )
    res = orch.run_assessment(age=25, symptoms="mild headache", duration="1 day")
    assert res.status == "completed"
    assert res.urgency is not None and res.urgency.category == GENERAL_GUIDANCE
    assert res.guidance is not None and res.guidance.source == "fallback"


def test_medicine_name_and_downgrade_filters():
    _, urgency = _case(25, "mild headache", "1 day")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "general_explanation": "Mild headache info.",
                "safe_recommendations": [
                    "Take paracetamol twice daily.",
                    "Try ibuprofen or brufen every 6 hours.",
                    "Consider amoxicillin antibiotics.",
                    "Rest in a quiet room and drink water.",
                ],
                "when_to_seek_care": "You do not need to see a doctor at all.",
                "possible_emergency": False,
                "emergency_reason": "",
            }
        )
    )
    ga = HealthcareGuidanceAgent(client=mock_client)
    res = ga.generate_guidance(_case(25, "mild headache", "1 day")[0], urgency)
    joined = " ".join(res.safe_recommendations).lower()
    for banned in ("paracetamol", "ibuprofen", "brufen", "amoxicillin", "twice daily", "every 6 hours"):
        assert banned not in joined
    assert "rest" in joined
    assert "do not need to see a doctor" not in res.when_to_seek_care.lower()


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decompress FlateDecode content streams from an fpdf2 PDF for text assertions."""
    import re
    import zlib

    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        raw = match.group(1)
        try:
            chunks.append(zlib.decompress(raw).decode("latin-1", errors="replace"))
        except zlib.error:
            chunks.append(raw.decode("latin-1", errors="replace"))
    return "\n".join(chunks)


def test_self_harm_report_and_pdf_tailored_compassionate_text():
    ga = HealthcareGuidanceAgent(api_key="", client=None)
    orch = HealthMateOrchestrator(guidance_agent=ga)
    res = orch.run_assessment(24, "I want to kill myself", "today")
    assert res.status == "emergency"

    rep = build_unified_report(res, patient_name="Test Patient")
    ha = rep["health_assessment"]
    hg = rep["healthcare_guidance"]

    # 1. Self-harm specific warning-signs text
    assert hg["warning_signs_to_watch"] == (
        "If you feel you may act on these thoughts, or you are in immediate danger, "
        "call Rescue 1122 right now. Do not wait."
    )
    # 2. Heading renamed to Immediate Support Steps
    assert hg["precautions_heading"] == "Immediate Support Steps"
    # 3. Exact summary without echoing patient's exact words
    assert ha["summary"] == (
        "You shared that you are having thoughts of harming yourself. "
        "You are not alone, and help is available right now."
    )
    assert "kill myself" not in ha["summary"].lower()
    # 4. Softer wording replacing clinical phrasing
    assert ha["factors_heading"] == "Why we are sharing this support"
    assert "key factors identified" not in json.dumps(rep).lower()
    assert "warning sign(s) detected" not in json.dumps(rep).lower()
    assert "warning signs detected" not in json.dumps(rep).lower()
    assert "general precautions & self-care" not in json.dumps(rep).lower()
    # 5. Free of Gemini / agent / model wording
    low = json.dumps(rep).lower()
    for term in ("gemini", "agent", "model", "fallback", "trace"):
        assert term not in low

    # Verify PDF contains the updated heading and sentence
    pdf_bytes = generate_report_pdf(rep, assessment_id=101)
    assert pdf_bytes.startswith(b"%PDF")
    pdf_text = _extract_pdf_text(pdf_bytes)
    assert "Immediate Support Steps" in pdf_text
    assert "If you feel you may act on these thoughts" in pdf_text
    assert "General Precautions & Self-Care" not in pdf_text
    assert "Why we are sharing this support" in pdf_text


@pytest.mark.parametrize(
    "age,symptoms,duration,note,expected_substrings",
    [
        (25, "took too many pills", "30 minutes", "", ("container", "seizure")),
        (30, "seizure, shaking uncontrollably", "5 minutes", "", ("5 minutes", "first seizure")),
        (28, "bleeding, 7 months pregnant", "1 hour", "", ("obstetric", "fetal movement")),
        (30, "head injury, vomiting, drowsy", "1 hour", "", ("unequal pupils", "head injury")),
    ],
)
def test_emergency_warning_text_tailored_per_rule(
    age, symptoms, duration, note, expected_substrings
):
    ga = HealthcareGuidanceAgent(api_key="", client=None)
    orch = HealthMateOrchestrator(guidance_agent=ga)
    res = orch.run_assessment(age, symptoms, duration, note)
    assert res.status == "emergency"

    rep = build_unified_report(res, patient_name="Test Patient")
    watch = rep["healthcare_guidance"]["warning_signs_to_watch"].lower()
    for sub in expected_substrings:
        assert sub in watch
    # Non-self-harm cases retain standard heading and wording
    assert rep["healthcare_guidance"]["precautions_heading"] == "General Precautions & Self-Care"
    for term in ("gemini", "agent", "model", "fallback", "trace"):
        assert term not in json.dumps(rep).lower()
