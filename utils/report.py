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
from utils.config import (
    DISCLAIMER_TEXT,
    EMERGENCY_CONTACT_RESCUE,
    get_emergency_contacts_text,
)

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

# Rule-specific "Warning Signs Requiring Medical Attention" messages so each
# emergency displays relevant guidance instead of generic breathing/chest-pain text.
_WARNING_SIGNS_BY_RULE: dict[str, str] = {
    "EMG_SELF_HARM": (
        f"If you feel you may act on these thoughts, or you are in immediate danger, "
        f"call Rescue {EMERGENCY_CONTACT_RESCUE} right now. Do not wait."
    ),
    "EMG_OVERDOSE": (
        "Seek emergency medical services immediately if the person becomes drowsy, "
        "confused, unresponsive, vomits repeatedly, has trouble breathing, or develops "
        "a seizure. Bring the container or label with you if it is safe to do so."
    ),
    "EMG_SEIZURE": (
        "Call emergency services immediately if the seizure lasts longer than 5 minutes, "
        "repeats without full recovery, causes an injury, involves breathing trouble, "
        "or is the person's first seizure."
    ),
    "EMG_PREGNANCY": (
        "Go to emergency obstetric care immediately for heavy bleeding, worsening "
        "abdominal or pelvic pain, dizziness, fainting, fever, fluid leakage, "
        "or reduced fetal movement."
    ),
    "EMG_HEAD_INJURY": (
        "Call emergency services immediately for repeated vomiting, worsening drowsiness, "
        "confusion, slurred speech, unequal pupils, severe headache, seizures, "
        "or any loss of consciousness after a head injury."
    ),
}


def _sanitize_text(text: str) -> str:
    """Remove internal/technical references while preserving clear clinical safety messaging."""
    cleaned = str(text or "").strip()
    for pattern, replacement in _TECHNICAL_SCRUB_PATTERNS:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def _resolve_warning_signs_text(urgency_category: str, triggered_ids: set[str]) -> str:
    """Return rule-tailored warning-signs text, prioritizing self-harm."""
    if "EMG_SELF_HARM" in triggered_ids:
        return _WARNING_SIGNS_BY_RULE["EMG_SELF_HARM"]
    for rule_id in ("EMG_OVERDOSE", "EMG_SEIZURE", "EMG_PREGNANCY", "EMG_HEAD_INJURY"):
        if rule_id in triggered_ids:
            return _WARNING_SIGNS_BY_RULE[rule_id]
    return _DEFAULT_WARNING_SIGNS_BY_CATEGORY.get(
        urgency_category,
        _DEFAULT_WARNING_SIGNS_BY_CATEGORY["GENERAL GUIDANCE"],
    )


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

    triggered_ids = {r.get("id", "") for r in urgency.triggered_rules}
    is_self_harm = "EMG_SELF_HARM" in triggered_ids

    symptoms_list = [s.strip() for s in patient.symptoms if s.strip()]
    symptoms_summary = ", ".join(s.title() for s in symptoms_list) or "Not specified"

    overview = _sanitize_text(guidance.general_explanation)
    precautions = [_sanitize_text(item) for item in guidance.safe_recommendations if item.strip()]
    next_steps = _sanitize_text(guidance.when_to_seek_care)

    if is_self_harm:
        mh_contacts = get_emergency_contacts_text(include_mental_health=True)
        summary = (
            "You shared that you are having thoughts of harming yourself. "
            "You are not alone, and help is available right now."
        )
        explanation = (
            "Immediate support from someone you trust or an emergency service "
            "matters right now. You deserve care, understanding, and a safe "
            "space to get through this moment."
        )
        recommended_action = (
            f"Please reach out to {mh_contacts} or a trusted person right away "
            "so you can stay safe and supported."
        )
        warning_items = ["Thoughts of self-harm — you deserve support right now."]
        factors_heading = "Why we are sharing this support"
        precautions_heading = "Immediate Support Steps"
    else:
        explanation = _sanitize_text(urgency.explanation)
        recommended_action = _sanitize_text(urgency.recommended_action)
        warning_items = list(urgency.warning_signs)
        factors_heading = "Key factors identified"
        precautions_heading = "General Precautions & Self-Care"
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
            "warning_signs": warning_items,
            "factors_heading": factors_heading,
        },
        "recommended_action": recommended_action,
        "healthcare_guidance": {
            "overview": overview,
            "precautions_heading": precautions_heading,
            "precautions_and_self_care": precautions,
            "warning_signs_to_watch": _resolve_warning_signs_text(
                urgency.category, triggered_ids
            ),
            "next_steps": next_steps,
        },
        "medical_disclaimer": DISCLAIMER_TEXT,
    }
