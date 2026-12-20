"""Agent 2: Urgency Assessment Agent.

Performs transparent, explainable, rule-based urgency classification so
patient safety always takes priority over LLM-generated guidance.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from agents.patient_agent import PatientRecord
from utils.config import EMERGENCY_LIMITATION_NOTE

EMERGENCY = "EMERGENCY"
NEEDS_MEDICAL_CONSULTATION = "NEEDS MEDICAL CONSULTATION"
GENERAL_GUIDANCE = "GENERAL GUIDANCE"


@dataclass(frozen=True)
class SafetyRule:
    """A single transparent rule evaluated by the Urgency Assessment Agent."""

    rule_id: str
    category: str
    label: str
    patterns: tuple[str, ...]
    explanation: str


# Explicit high-priority warning signs. Any single match triggers EMERGENCY.
EMERGENCY_RULES: tuple[SafetyRule, ...] = (
    SafetyRule(
        rule_id="EMG_BREATHING",
        category=EMERGENCY,
        label="Severe difficulty breathing",
        patterns=(
            r"\bsevere(?:ly)?\s+(?:difficulty|trouble)\s+breathing\b",
            r"\b(?:difficulty|trouble|struggling)\s+breathing\b",
            r"\bcan(?:'t|not)\s+breathe\b",
            r"\bgasping\s+for\s+air\b",
            r"\bsevere\s+shortness\s+of\s+breath\b",
            r"\bshortness\s+of\s+breath\s+at\s+rest\b",
            r"\bchoking\b",
            r"\bturning\s+blue\b",
            r"\bblue\s+lips\b",
        ),
        explanation=(
            "Reported breathing difficulty can indicate a serious airway, lung, "
            "or heart emergency requiring immediate medical evaluation."
        ),
    ),
    SafetyRule(
        rule_id="EMG_CHEST_PAIN",
        category=EMERGENCY,
        label="Chest pain or pressure",
        patterns=(
            r"\bchest\s+pain\b",
            r"\bchest\s+pressure\b",
            r"\bchest\s+tightness\b",
            r"\bcrushing\s+chest\b",
            r"\bpain\s+in\s+(?:my\s+|the\s+)?chest\b",
            r"\bpressure\s+in\s+(?:my\s+|the\s+)?chest\b",
            r"\bheart\s+attack\b",
        ),
        explanation=(
            "Chest pain, pressure, or tightness can be a warning sign of a "
            "serious cardiac or respiratory emergency."
        ),
    ),
    SafetyRule(
        rule_id="EMG_UNCONSCIOUS",
        category=EMERGENCY,
        label="Unconsciousness or inability to wake",
        patterns=(
            r"\bunconscious(?:ness)?\b",
            r"\bunresponsive\b",
            r"\b(?:inability|unable|cannot|can't)\s+to\s+wake\b",
            r"\bwon(?:'t|not)\s+wake\b",
            r"\bnot\s+waking\s+up\b",
            r"\bpassed\s+out\b",
            r"\bloss\s+of\s+consciousness\b",
        ),
        explanation=(
            "Unconsciousness, unresponsiveness, or difficulty waking up is a "
            "critical warning sign that requires emergency services immediately."
        ),
    ),
    SafetyRule(
        rule_id="EMG_BLEEDING",
        category=EMERGENCY,
        label="Severe uncontrolled bleeding",
        patterns=(
            r"\bsevere\s+(?:uncontrolled\s+)?bleeding\b",
            r"\buncontrolled\s+bleeding\b",
            r"\bheavy\s+bleeding\b",
            r"\bbleeding\s+(?:won't|will\s+not|doesn't)\s+stop\b",
            r"\bcoughing\s+up\s+blood\b",
            r"\bvomiting\s+blood\b",
        ),
        explanation=(
            "Severe or uncontrolled bleeding can become life-threatening quickly "
            "and requires immediate emergency care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_STROKE",
        category=EMERGENCY,
        label="Possible sudden signs of stroke",
        patterns=(
            r"\bfac(?:e|ial)\s+droop(?:ing)?\b",
            r"\barm\s+weakness\b",
            r"\bspeech\s+difficulty\b",
            r"\bslurred\s+speech\b",
            r"\btrouble\s+speaking\b",
            r"\bcannot\s+speak\b",
            r"\bcan't\s+speak\b",
            r"\bsudden\s+numbness\b",
            r"\bsudden\s+weakness\b",
            r"\bsigns\s+of\s+(?:a\s+)?stroke\b",
            r"\bstroke\b",
        ),
        explanation=(
            "Sudden facial drooping, arm weakness, speech difficulty, or sudden "
            "numbness are potential stroke warning signs requiring urgent emergency care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_ALLERGY",
        category=EMERGENCY,
        label="Severe allergic reaction or throat swelling",
        patterns=(
            r"\bsevere\s+allergic\s+reaction\b",
            r"\banaphylaxis\b",
            r"\banaphylactic\b",
            r"\bswelling\s+of\s+(?:the\s+)?throat\b",
            r"\bthroat\s+swelling\b",
            r"\bswollen\s+throat\b",
            r"\bswelling\s+of\s+(?:the\s+)?tongue\b",
            r"\btongue\s+swelling\b",
            r"\bswollen\s+tongue\b",
            r"\bthroat\s+closing\b",
        ),
        explanation=(
            "A severe allergic reaction or swelling of the throat or tongue can "
            "block breathing and requires immediate emergency medical attention."
        ),
    ),
)

# Rules indicating a person should consult a qualified healthcare professional.
CONSULTATION_RULES: tuple[SafetyRule, ...] = (
    SafetyRule(
        rule_id="CON_PERSISTENT_FEVER",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Persistent or high fever",
        patterns=(
            r"\bpersistent\s+fever\b",
            r"\bhigh\s+fever\b",
            r"\bprolonged\s+fever\b",
            r"\bongoing\s+fever\b",
            r"\bvery\s+high\s+temperature\b",
            r"\b(?:10[3-9]|11\d)\s*(?:f|°f|degrees)?\b",
            r"\b(?:39|40|41)(?:\.\d)?\s*(?:c|°c)\b",
        ),
        explanation=(
            "A persistent or high fever should be evaluated by a healthcare "
            "professional to identify the underlying cause."
        ),
    ),
    SafetyRule(
        rule_id="CON_SEVERE_PAIN",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Severe or worsening pain",
        patterns=(
            r"\bsevere\s+(?:pain|headache|abdominal\s+pain|stomach\s+pain|back\s+pain)\b",
            r"\bworsening\s+(?:pain|symptoms|fever|cough)\b",
            r"\bgetting\s+worse\b",
            r"\bintense\s+pain\b",
            r"\bworst\s+headache\b",
            r"\bstiff\s+neck\b",
        ),
        explanation=(
            "Severe, intense, or worsening symptoms warrant prompt evaluation "
            "by a qualified healthcare professional."
        ),
    ),
    SafetyRule(
        rule_id="CON_PERSISTENT_SYMPTOMS",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Persistent or recurring symptoms",
        patterns=(
            r"\bpersistent\s+(?:cough|vomiting|diarrhea|nausea|headache|pain|dizziness|rash)\b",
            r"\brepeated\s+vomiting\b",
            r"\bunable\s+to\s+keep\s+fluids\b",
            r"\bsigns\s+of\s+dehydration\b",
            r"\bdehydration\b",
            r"\bconfusion\b",
            r"\bfainting\b",
            r"\bpersistent\s+dizziness\b",
        ),
        explanation=(
            "Persistent or concerning symptoms should be assessed by a "
            "qualified healthcare professional."
        ),
    ),
    SafetyRule(
        rule_id="CON_INFECTION_SIGNS",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Possible infection or systemic signs",
        patterns=(
            r"\bfever\s+with\s+rash\b",
            r"\bpainful\s+urination\b",
            r"\bburning\s+urination\b",
            r"\bear\s+pain\b",
            r"\bblood\s+in\s+(?:urine|stool|phlegm|sputum)\b",
            r"\bswelling\s+and\s+redness\b",
            r"\binfected\s+wound\b",
            r"\bpus\b",
        ),
        explanation=(
            "These symptoms may require professional medical assessment and "
            "targeted evaluation."
        ),
    ),
    SafetyRule(
        rule_id="CON_MILD_FEVER",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Fever reported (monitor closely / consult if persistent)",
        patterns=(r"\bfever\b",),
        explanation=(
            "A reported fever should be monitored carefully; consult a "
            "healthcare professional if it lasts more than a couple of days, "
            "becomes high, or is accompanied by other concerning symptoms."
        ),
    ),
)

_NEGATION_PREFIX = re.compile(
    r"\b(?:no|without|denies|denied|not\s+having|no\s+signs\s+of)\s+(?:\w+\s+){0,2}$",
    flags=re.IGNORECASE,
)


@dataclass
class UrgencyResult:
    """Structured output produced by the Urgency Assessment Agent."""

    category: str
    explanation: str
    recommended_action: str
    triggered_rules: list[dict[str, str]] = field(default_factory=list)
    warning_signs: list[str] = field(default_factory=list)
    disclaimer_note: str = EMERGENCY_LIMITATION_NOTE

    @property
    def is_emergency(self) -> bool:
        """Return True if the case triggered an emergency warning rule."""
        return self.category == EMERGENCY

    def to_dict(self) -> dict[str, Any]:
        """Return a dictionary representation of the urgency assessment."""
        return {
            "category": self.category,
            "is_emergency": self.is_emergency,
            "explanation": self.explanation,
            "recommended_action": self.recommended_action,
            "warning_signs": list(self.warning_signs),
            "triggered_rules": list(self.triggered_rules),
            "disclaimer_note": self.disclaimer_note,
        }


class UrgencyAssessmentAgent:
    """Evaluates structured patient information using transparent safety rules."""

    name: str = "Urgency Assessment Agent"
    role: str = "Classifies urgency with explainable rule-based safety checks."

    def __init__(
        self,
        emergency_rules: tuple[SafetyRule, ...] = EMERGENCY_RULES,
        consultation_rules: tuple[SafetyRule, ...] = CONSULTATION_RULES,
    ) -> None:
        self.emergency_rules = emergency_rules
        self.consultation_rules = consultation_rules

    def assess(self, patient: PatientRecord) -> UrgencyResult:
        """Classify patient urgency as EMERGENCY, NEEDS MEDICAL CONSULTATION, or GENERAL GUIDANCE."""
        if not patient.valid:
            raise ValueError(
                "Cannot assess urgency for an invalid PatientRecord."
            )

        combined_text = self._build_searchable_text(patient)
        duration_text = patient.duration.lower()

        # Priority 1: Emergency warning signs always take precedence.
        emergency_matches = self._evaluate_rules(self.emergency_rules, combined_text)
        if emergency_matches:
            warning_signs = [m["label"] for m in emergency_matches]
            reasons = " ".join(m["reason"] for m in emergency_matches)
            return UrgencyResult(
                category=EMERGENCY,
                explanation=(
                    f"Potential emergency warning sign(s) detected: {', '.join(warning_signs)}. "
                    f"{reasons}"
                ),
                recommended_action=(
                    "Contact local emergency services or go to the nearest emergency "
                    "department immediately. Do not wait for automated guidance before "
                    "seeking urgent care."
                ),
                triggered_rules=emergency_matches,
                warning_signs=warning_signs,
            )

        # Priority 2: Medical consultation rules (symptoms, duration, or age caution).
        consultation_matches = self._evaluate_rules(
            self.consultation_rules, combined_text
        )

        # Keep fever rule smarter: brief mild fever is still worth consultation note,
        # and prolonged duration (>= 3 days or weeks/months) escalates any symptom set.
        duration_flag = self._check_prolonged_duration(duration_text)
        if duration_flag:
            consultation_matches.append(duration_flag)

        age_flag = self._check_age_caution(patient.age, combined_text)
        if age_flag:
            consultation_matches.append(age_flag)

        # Avoid duplicate MILD_FEVER trigger when PERSISTENT_FEVER already matched.
        matched_ids = {m["id"] for m in consultation_matches}
        if "CON_PERSISTENT_FEVER" in matched_ids and "CON_MILD_FEVER" in matched_ids:
            consultation_matches = [
                m for m in consultation_matches if m["id"] != "CON_MILD_FEVER"
            ]

        if consultation_matches:
            warning_signs = [m["label"] for m in consultation_matches]
            reasons = " ".join(m["reason"] for m in consultation_matches)
            return UrgencyResult(
                category=NEEDS_MEDICAL_CONSULTATION,
                explanation=(
                    f"No listed emergency warning signs were matched, but the following "
                    f"factor(s) suggest professional medical evaluation: {', '.join(warning_signs)}. "
                    f"{reasons}"
                ),
                recommended_action=(
                    "Schedule an appointment or consult a qualified healthcare professional "
                    "for a proper evaluation. Seek immediate emergency care if symptoms worsen "
                    "suddenly or new warning signs appear."
                ),
                triggered_rules=consultation_matches,
                warning_signs=warning_signs,
            )

        # Priority 3: General educational guidance.
        return UrgencyResult(
            category=GENERAL_GUIDANCE,
            explanation=(
                "The reported symptoms and duration did not match any emergency or "
                "specific medical-consultation rules in this educational prototype."
            ),
            recommended_action=(
                "Review general self-care guidance below and monitor your symptoms. "
                "Consult a qualified healthcare professional if symptoms worsen, persist, "
                "or cause concern."
            ),
            triggered_rules=[],
            warning_signs=[],
        )

    @staticmethod
    def _build_searchable_text(patient: PatientRecord) -> str:
        """Combine reported symptoms and additional notes for rule matching."""
        parts = list(patient.symptoms)
        if patient.additional_information:
            parts.append(patient.additional_information)
        return " ; ".join(parts).lower()

    @staticmethod
    def _evaluate_rules(
        rules: tuple[SafetyRule, ...], text: str
    ) -> list[dict[str, str]]:
        """Return metadata for every rule matched in text (skipping negated phrases)."""
        matches: list[dict[str, str]] = []
        for rule in rules:
            matched_phrase = UrgencyAssessmentAgent._find_non_negated_match(
                rule.patterns, text
            )
            if matched_phrase:
                matches.append(
                    {
                        "id": rule.rule_id,
                        "label": rule.label,
                        "matched_text": matched_phrase,
                        "reason": rule.explanation,
                    }
                )
        return matches

    @staticmethod
    def _find_non_negated_match(patterns: tuple[str, ...], text: str) -> str | None:
        """Find the first regex match that is not directly preceded by a negation."""
        for pattern in patterns:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE):
                start = match.start()
                prefix = text[max(0, start - 25) : start]
                if _NEGATION_PREFIX.search(prefix):
                    continue
                return match.group(0)
        return None

    @staticmethod
    def _check_prolonged_duration(duration_text: str) -> dict[str, str] | None:
        """Flag symptoms that have lasted 3 or more days, weeks, or months."""
        # Check explicit numeric days (e.g. "4 days", "5 day").
        day_match = re.search(r"\b(\d+)\s*days?\b", duration_text)
        if day_match and int(day_match.group(1)) >= 3:
            return {
                "id": "CON_PROLONGED_DURATION",
                "label": f"Prolonged symptom duration ({day_match.group(0)})",
                "matched_text": day_match.group(0),
                "reason": (
                    "Symptoms lasting 3 days or longer should generally be discussed "
                    "with a healthcare professional."
                ),
            }

        # Check weeks, months, or vague prolonged phrasing.
        prolonged_match = re.search(
            r"\b(?:\d+\s*)?(?:weeks?|months?|several\s+days|many\s+days|over\s+a\s+week)\b",
            duration_text,
        )
        if prolonged_match:
            return {
                "id": "CON_PROLONGED_DURATION",
                "label": f"Prolonged symptom duration ({prolonged_match.group(0)})",
                "matched_text": prolonged_match.group(0),
                "reason": (
                    "Ongoing symptoms lasting several days, weeks, or months warrant "
                    "evaluation by a healthcare professional."
                ),
            }

        return None

    @staticmethod
    def _check_age_caution(age: int | None, text: str) -> dict[str, str] | None:
        """Add consultation caution for very young children or older adults with fever."""
        if age is None:
            return None
        if age <= 2 and re.search(r"\bfever\b", text):
            return {
                "id": "CON_AGE_INFANT_FEVER",
                "label": "Fever in a very young child",
                "matched_text": f"age {age} with fever",
                "reason": (
                    "Fever in infants and toddlers should be promptly evaluated "
                    "by a pediatric healthcare professional."
                ),
            }
        return None
