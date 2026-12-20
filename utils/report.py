"""Builds one unified, sanitized patient-facing report from an assessment result.

All internal agent names, Gemini details, model versions, API status, fallback
flags, and orchestration traces are strictly excluded from the output dictionary.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from agents.urgency_agent import EMERGENCY, NEEDS_MEDICAL_CONSULTATION
from orchestrator import AssessmentResult
from utils.config import DISCLAIMER_TEXT

# Clean any internal technical phrasing that may appear in underlying helper text.
_TECHNICAL_SCRUB_PATTERNS: tuple[tuple[str, str], ...] = (
    (
        r"HealthMate AI did not wait for an external AI model so you can see this safety guidance right away\.",
        "Please prioritize immediate medical evaluation and do not delay care.",
    ),
    (
        r"This prototype cannot diagnose the cause of your symptoms\.",
        "This assessment cannot diagnose the cause of your symptoms.",
    ),
    (
        r"in this educational prototype",
        "in this assessment",
    ),
    (
        r"None of the prototype's emergency or specific consultation rules were triggered\.",
        "No listed emergency or specific consultation warning signs were identified.",
    ),
    (
        r"our rule-based medical consultation criteria",
        "standard safety criteria",
    ),
    (
        r"this tool cannot provide a medical diagnosis",
        "this assessment cannot provide a medical diagnosis",
    ),
    (
        r"Do not wait for automated guidance before seeking urgent care\.",
        "Do not wait before seeking urgent medical care.",
    ),
)

_DEFAULT_WARNING_SIGNS_BY_CATEGORY = {
    EMERGENCY: (
        "Worsening difficulty breathing, severe chest pain, confusion, "
        "unresponsiveness, uncontrolled bleeding, or sudden weakness require "
        "immediate emergency services."
    ),
    NEEDS_MEDICAL_CONSULTATION: (
        "Seek immediate emergency medical care if you develop difficulty breathing, "
        "chest pain or pressure, severe bleeding, confusion, sudden weakness, "
        "or symptoms that rapidly worsen."
    ),
    "GENERAL GUIDANCE": (
        "Consult a qualified healthcare professional if symptoms persist, worsen, "
        "or interfere with daily activities. Seek immediate emergency care for "
        "serious warning signs such as trouble breathing, chest pain, or fainting."
    ),
}


def _sanitize_text(text: str) -> str:
    """Remove internal/technical references while preserving clear clinical safety messaging."""
    cleaned = str(text or "").strip()
    for pattern, replacement in _TECHNICAL_SCRUB_PATTERNS:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def build_unified_report(
    assessment: AssessmentResult,
    patient_name: str,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Create one unified patient-facing report dict with no internal technical metadata."""
    if assessment.urgency is None or assessment.guidance is None:
        raise ValueError("Cannot build a unified report from an incomplete assessment.")

    patient = assessment.patient
    urgency = assessment.urgency
    guidance = assessment.guidance
    timestamp = created_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    symptoms_list = [s.strip() for s in patient.symptoms if s.strip()]
    symptoms_summary = ", ".join(s.title() for s in symptoms_list) or "Not specified"

    explanation = _sanitize_text(urgency.explanation)
    recommended_action = _sanitize_text(urgency.recommended_action)
    overview = _sanitize_text(guidance.general_explanation)
    precautions = [_sanitize_text(item) for item in guidance.safe_recommendations if item.strip()]
    next_steps = _sanitize_text(guidance.when_to_seek_care)

    if urgency.category == EMERGENCY:
        summary = (
            f"Your reported details ({symptoms_summary}) include potential emergency "
            "warning signs that require immediate medical attention."
        )
    elif urgency.category == NEEDS_MEDICAL_CONSULTATION:
        summary = (
            f"Based on your reported symptoms ({symptoms_summary}) and duration "
            f"({patient.duration}), a consultation with a qualified healthcare "
            "professional is recommended."
        )
    else:
        summary = (
            f"For your reported symptoms ({symptoms_summary}) lasting {patient.duration}, "
            "general educational guidance and symptom monitoring are suggested."
        )

    return {
        "assessment_date": timestamp,
        "patient_information": {
            "patient_name": patient_name.strip() or "Patient",
            "age": patient.age,
            "symptoms": symptoms_list,
            "symptoms_summary": symptoms_summary,
            "duration": patient.duration,
            "additional_information": patient.additional_information or "None provided",
        },
        "health_assessment": {
            "urgency_category": urgency.category,
            "summary": summary,
            "explanation": explanation,
            "warning_signs": list(urgency.warning_signs),
        },
        "recommended_action": recommended_action,
        "healthcare_guidance": {
            "overview": overview,
            "precautions_and_self_care": precautions,
            "warning_signs_to_watch": _DEFAULT_WARNING_SIGNS_BY_CATEGORY.get(
                urgency.category,
                _DEFAULT_WARNING_SIGNS_BY_CATEGORY["GENERAL GUIDANCE"],
            ),
            "next_steps": next_steps,
        },
        "medical_disclaimer": DISCLAIMER_TEXT,
    }
