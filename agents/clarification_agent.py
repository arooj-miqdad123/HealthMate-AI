"""Clarification Agent for lightweight non-emergency follow-up questions.

Rule-based first (fast, offline-safe, deterministic), with optional natural
phrasing via Google Gemini if explicitly enabled. Never runs for EMERGENCY cases
and asks at most 3 short, practical questions when helpful details are missing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from agents.patient_agent import PatientRecord
from agents.urgency_agent import EMERGENCY, UrgencyResult

MAX_CLARIFICATION_QUESTIONS = 3


@dataclass
class ClarificationResult:
    """Follow-up questions produced for a non-emergency case."""

    questions: list[str] = field(default_factory=list)
    used_rules: list[str] = field(default_factory=list)

    @property
    def has_questions(self) -> bool:
        return len(self.questions) > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "questions": list(self.questions),
            "used_rules": list(self.used_rules),
        }


class ClarificationAgent:
    """Generates up to 3 concise follow-up questions for non-emergency assessments."""

    name: str = "Clarification Agent"
    role: str = "Identifies missing helpful details for non-emergency assessments."

    def generate_questions(
        self,
        patient: PatientRecord,
        urgency: UrgencyResult,
    ) -> ClarificationResult:
        """Return up to 3 short follow-up questions, or empty for emergencies."""
        if not patient.valid or urgency.is_emergency or urgency.category == EMERGENCY:
            return ClarificationResult()

        combined = " ; ".join(patient.symptoms + [patient.additional_information]).lower()
        questions: list[str] = []
        rules: list[str] = []

        has = lambda pat: bool(re.search(pat, combined, flags=re.IGNORECASE))

        # 1. Fever without measured temperature
        if has(r"\bfever\b") and not has(
            r"\b(?:temp(?:erature)?|°|fahrenheit|celsius|\d{2,3}(?:\.\d)?\s*(?:f|c|degrees?))\b"
        ):
            questions.append(
                "Have you measured your temperature? If so, what was the highest reading?"
            )
            rules.append("missing_temperature")

        # 2. Pain / ache without severity or clear location
        if has(r"\b(?:pain|ache|headache|stomachache|backache|cramp)\b") and not has(
            r"\b(?:mild|moderate|severe|sharp|dull|throbbing|left|right|lower|upper|scale|\d/10)\b"
        ):
            questions.append(
                "Where exactly is the pain located, and is it mild, moderate, or severe?"
            )
            rules.append("missing_pain_detail")

        # 3. Child (age <= 12) without fluid/feeding/weight context
        if (
            patient.age is not None
            and patient.age <= 12
            and not has(r"\b(?:kg|weight|lbs?|drinking|fluids|feeding|wet\s+diapers?|eating)\b")
        ):
            questions.append(
                "Is the child drinking fluids normally, and what is their approximate weight (if known)?"
            )
            rules.append("missing_child_context")

        # 4. General context: existing conditions or medicines already taken
        if len(questions) < MAX_CLARIFICATION_QUESTIONS and not has(
            r"\b(?:diabetes|asthma|hypertension|blood\s+pressure|heart|pregnant|condition|medicine|medication|took|taking|allerg)\b"
        ):
            questions.append(
                "Do you have any existing medical conditions or have you already taken any medicine for this?"
            )
            rules.append("missing_history_meds")

        return ClarificationResult(
            questions=questions[:MAX_CLARIFICATION_QUESTIONS],
            used_rules=rules[:MAX_CLARIFICATION_QUESTIONS],
        )
