"""Agent 3: Healthcare Guidance Agent.

Generates understandable, safe, general healthcare guidance using Google's
Gemini API via the modern ``google-genai`` SDK, with safe predefined fallback
responses when no API key is configured or when the API is unavailable.

Includes:
- Rule-specific local emergency guidance (self-harm, overdose, seizure, generic)
  with configurable Rescue 1122 / Edhi 115 contacts (and optional mental-health line)
- Escalate-only ``possible_emergency`` field parsed from the single Gemini call
- Strengthened medication-name and dosing instruction filtering
- Safe Python logging (never logs API keys, headers, or patient text)
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from agents.patient_agent import PatientRecord
from agents.urgency_agent import (
    EMERGENCY,
    GENERAL_GUIDANCE,
    NEEDS_MEDICAL_CONSULTATION,
    UrgencyResult,
)
from utils.config import (
    EMERGENCY_CONTACT_EDHI,
    EMERGENCY_CONTACT_RESCUE,
    MENTAL_HEALTH_HELPLINE,
    get_emergency_contacts_text,
    get_gemini_api_key,
    get_gemini_model,
)

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:  # pragma: no cover - handled gracefully if package missing
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are the Healthcare Guidance Agent inside HealthMate AI, an educational "
    "healthcare assistance prototype. Provide clear, calm, respectful, general "
    "health information in simple language.\n"
    "STRICT SAFETY RULES:\n"
    "1. Never diagnose a disease or claim certainty about a condition.\n"
    "2. Never prescribe medicines, recommend specific medication names, over-the-counter "
    "drugs, medication dosages, or dosing schedules.\n"
    "3. Never contradict or downgrade the provided urgency assessment category.\n"
    "4. Clearly state that this information does not replace a qualified healthcare professional.\n"
    "5. Keep recommendations general, practical, and low-risk (e.g., rest, hydration, "
    "monitoring symptoms, preparing notes for a doctor).\n"
    "6. If the described case contains a serious potential emergency that may have been missed, "
    "set 'possible_emergency' to true and give a brief 'emergency_reason'; otherwise false and ''.\n"
    "7. Respond ONLY with a valid JSON object with keys: "
    "'general_explanation' (string), 'safe_recommendations' (list of 3-5 short strings), "
    "'when_to_seek_care' (string), 'possible_emergency' (boolean), and 'emergency_reason' (string)."
)

# Dosage pattern: e.g., "500 mg", "10 ml", "2 tablets".
_DOSAGE_PATTERN = re.compile(
    r"\b\d+\s*(?:mg|ml|mcg|g|iu|units?|tablets?|capsules?|pills?|drops?|teaspoons?|tbsp|tsp)\b",
    flags=re.IGNORECASE,
)

# Readable list of medicine names & dosing phrases to strip from recommendations.
FORBIDDEN_MEDICATION_TERMS: tuple[str, ...] = (
    "paracetamol",
    "acetaminophen",
    "panadol",
    "tylenol",
    "ibuprofen",
    "brufen",
    "advil",
    "aspirin",
    "naproxen",
    "diclofenac",
    "antibiotic",
    "antibiotics",
    "amoxicillin",
    "azithromycin",
    "ciprofloxacin",
    "augmentin",
    "steroid",
    "steroids",
    "prednisolone",
    "dexamethasone",
    "cough syrup",
    "antihistamine",
    "cetirizine",
    "loratadine",
    "omeprazole",
    "panadol cf",
    "disprin",
    "ponstan",
    "twice daily",
    "three times daily",
    "once daily",
    "twice a day",
    "three times a day",
    "every 4 hours",
    "every 6 hours",
    "every 8 hours",
    "every 12 hours",
    "over-the-counter pain reliever",
    "otc pain reliever",
)

_FORBIDDEN_MED_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in FORBIDDEN_MEDICATION_TERMS) + r")\b"
    r"|\btake\s+(?:\d+|one|two|three|a\s+dose)\b",
    flags=re.IGNORECASE,
)

_DOWNGRADE_CARE_PHRASES: tuple[str, ...] = (
    "no need to see a doctor",
    "no medical care needed",
    "don't need to see a doctor",
    "do not need to see a doctor",
    "no need for a doctor",
    "you don't need medical",
    "you do not need medical",
    "doctor is not necessary",
    "unnecessary to see a doctor",
)


@dataclass
class GuidanceResult:
    """Structured output produced by the Healthcare Guidance Agent."""

    general_explanation: str
    safe_recommendations: list[str] = field(default_factory=list)
    when_to_seek_care: str = ""
    source: str = "fallback"  # "gemini" | "fallback" | "emergency_protocol"
    model_used: str | None = None
    note: str = ""
    possible_emergency: bool = False
    emergency_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return a dictionary representation of the guidance result."""
        return {
            "general_explanation": self.general_explanation,
            "safe_recommendations": list(self.safe_recommendations),
            "when_to_seek_care": self.when_to_seek_care,
            "source": self.source,
            "model_used": self.model_used,
            "note": self.note,
            "possible_emergency": self.possible_emergency,
            "emergency_reason": self.emergency_reason,
        }


class HealthcareGuidanceAgent:
    """Generates safe, non-diagnostic healthcare guidance with Gemini + fallback."""

    name: str = "Healthcare Guidance Agent"
    role: str = "Produces clear, safe, general healthcare guidance."

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        client: Any = None,
    ) -> None:
        self._explicit_api_key = api_key
        self.model = model or get_gemini_model()
        self._client = client

    def build_emergency_guidance(self, urgency: UrgencyResult) -> GuidanceResult:
        """Return immediate, rule-specific emergency guidance without calling Gemini."""
        triggered_ids = {r.get("id", "") for r in urgency.triggered_rules}
        contacts = get_emergency_contacts_text(include_mental_health=False)
        warning_text = (
            ", ".join(urgency.warning_signs)
            if urgency.warning_signs
            else "serious warning signs"
        )

        # Self-harm / suicidal thoughts — compassionate, immediate human support.
        if "EMG_SELF_HARM" in triggered_ids:
            mh_contacts = get_emergency_contacts_text(include_mental_health=True)
            recs = [
                f"Please contact emergency services ({mh_contacts}) or reach out to a trusted family member, friend, or healthcare professional right away.",
                "Do not stay alone right now — move to a safe place with someone you trust if possible.",
                "Move away from anything you could use to hurt yourself while you wait for help.",
                "You do not have to carry this alone; support is available immediately.",
            ]
            if MENTAL_HEALTH_HELPLINE:
                recs.append(f"Mental-health support line: {MENTAL_HEALTH_HELPLINE}.")
            return GuidanceResult(
                general_explanation=(
                    "We care about your safety. It sounds like you may be going through "
                    "a very difficult moment, and immediate support from a real person or "
                    "emergency service is important right now."
                ),
                safe_recommendations=recs,
                when_to_seek_care=(
                    f"Call {mh_contacts} or go to the nearest emergency department immediately."
                ),
                source="emergency_protocol",
                model_used=None,
                note="Emergency safety protocol activated locally (Gemini API bypassed).",
            )

        # Overdose / poisoning.
        if "EMG_OVERDOSE" in triggered_ids:
            return GuidanceResult(
                general_explanation=(
                    f"Immediate emergency care is required because the reported information "
                    f"matched potential warning sign(s): {warning_text}."
                ),
                safe_recommendations=[
                    f"Call {contacts} or go to the nearest emergency department immediately.",
                    "Do NOT induce vomiting unless specifically instructed by medical staff.",
                    "Bring the pill bottle, chemical container, or package label to emergency responders if it is safe to do so.",
                    "Stay with someone if possible and avoid driving yourself.",
                ],
                when_to_seek_care=(
                    f"Seek emergency medical care right now ({contacts}). Do not wait for symptoms to worsen."
                ),
                source="emergency_protocol",
                model_used=None,
                note="Emergency safety protocol activated locally (Gemini API bypassed).",
            )

        # Seizure / convulsions / fits.
        if "EMG_SEIZURE" in triggered_ids:
            return GuidanceResult(
                general_explanation=(
                    f"Immediate emergency care is recommended because the reported information "
                    f"matched potential warning sign(s): {warning_text}."
                ),
                safe_recommendations=[
                    f"Call {contacts} or seek emergency medical assistance immediately.",
                    "Protect the person's head with something soft and clear nearby hard or sharp objects.",
                    "Do NOT put anything in the person's mouth and do NOT restrain their movements.",
                    "Once shaking stops, gently turn them onto their side if they are breathing normally and note how long it lasted.",
                ],
                when_to_seek_care=(
                    f"Seek emergency medical care right now ({contacts}), especially if the seizure lasts more than 5 minutes or repeats."
                ),
                source="emergency_protocol",
                model_used=None,
                note="Emergency safety protocol activated locally (Gemini API bypassed).",
            )

        # Default emergency protocol for all other emergency rules.
        return GuidanceResult(
            general_explanation=(
                f"Immediate attention is recommended because the reported information "
                f"matched potential emergency warning sign(s): {warning_text}. "
                "HealthMate AI did not wait for an external AI model so you can see "
                "this safety guidance right away."
            ),
            safe_recommendations=[
                f"Contact local emergency services ({contacts}) or go to the nearest emergency department immediately.",
                "If possible, ask a family member, friend, or bystander to stay with you and help arrange urgent care.",
                "Avoid driving yourself if you feel faint, confused, short of breath, or have chest pain.",
                "Keep a brief note of when the symptoms started to share with emergency responders.",
            ],
            when_to_seek_care=(
                f"Seek emergency medical care right now ({contacts}). Do not wait to see if these "
                "symptoms improve on their own."
            ),
            source="emergency_protocol",
            model_used=None,
            note="Emergency safety protocol activated locally (Gemini API bypassed).",
        )

    def generate_guidance(
        self,
        patient: PatientRecord,
        urgency: UrgencyResult,
    ) -> GuidanceResult:
        """Generate guidance aligned with the urgency assessment.

        EMERGENCY cases ALWAYS return local emergency guidance immediately and
        never call the Gemini API.
        """
        if urgency.is_emergency or urgency.category == EMERGENCY:
            return self.build_emergency_guidance(urgency)

        client = self._resolve_client()
        if client is None:
            logger.info("Gemini client unavailable; using safe fallback guidance.")
            return self._build_fallback_guidance(
                patient=patient,
                urgency=urgency,
                note=(
                    "Gemini API key is not configured. Showing safe predefined "
                    "educational guidance instead."
                ),
            )

        prompt = self._build_prompt(patient, urgency)

        try:
            config: Any = None
            if genai_types is not None:
                config = genai_types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.3,
                    max_output_tokens=650,
                    response_mime_type="application/json",
                )
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )
            raw_text = self._extract_response_text(response)
            if not raw_text:
                logger.warning("Gemini returned an empty response; using safe fallback.")
                return self._build_fallback_guidance(
                    patient=patient,
                    urgency=urgency,
                    note="AI guidance returned an empty response. Showing safe fallback guidance.",
                )
            parsed = self._parse_guidance_response(raw_text, urgency)
            if parsed is None:
                logger.warning("Gemini response failed JSON safety parsing; using safe fallback.")
                return self._build_fallback_guidance(
                    patient=patient,
                    urgency=urgency,
                    note="AI guidance could not be parsed safely. Showing safe fallback guidance.",
                )
            return parsed
        except Exception as exc:
            # Log ONLY error class and a generic message — never keys, headers, or patient text.
            logger.warning(
                "Gemini API call failed (%s); using safe fallback guidance.",
                type(exc).__name__,
            )
            return self._build_fallback_guidance(
                patient=patient,
                urgency=urgency,
                note=(
                    "Gemini API is temporarily unavailable or returned an error. "
                    "Showing safe predefined educational guidance instead."
                ),
            )

    def _resolve_client(self) -> Any:
        """Return an injected client or build a google-genai client if key is set."""
        if self._client is not None:
            return self._client
        if genai is None:
            return None
        api_key = (
            self._explicit_api_key
            if self._explicit_api_key is not None
            else get_gemini_api_key()
        )
        if not api_key:
            return None
        return genai.Client(api_key=api_key)

    @staticmethod
    def _build_prompt(patient: PatientRecord, urgency: UrgencyResult) -> str:
        """Build a minimized, non-identifying prompt for the Gemini API."""
        payload = patient.to_minimal_payload()
        symptoms_text = ", ".join(payload["symptoms"])
        additional = payload["additional_information"] or "None provided"
        return (
            "Generate safe, general educational healthcare guidance for the following "
            "anonymized prototype case.\n\n"
            f"Patient Age: {payload['age']}\n"
            f"Reported Symptoms: {symptoms_text}\n"
            f"Duration: {payload['duration']}\n"
            f"Additional Information: {additional}\n"
            f"Rule-Based Urgency Category (MUST NOT be downgraded or contradicted): "
            f"{urgency.category}\n"
            f"Urgency Assessment Explanation: {urgency.explanation}\n\n"
            "Return JSON with exactly these keys:\n"
            "- general_explanation: 2-4 simple, empathetic sentences explaining the situation "
            "without diagnosing.\n"
            "- safe_recommendations: list of 3-5 brief, low-risk self-care or preparation tips "
            "with NO medicines, drug names, or dosages.\n"
            "- when_to_seek_care: 1-3 sentences aligned with the urgency category explaining "
            "when to consult a qualified healthcare professional or seek emergency care.\n"
            "- possible_emergency: true ONLY if this case appears to describe a serious "
            "potential emergency that may require immediate urgent care; otherwise false.\n"
            "- emergency_reason: brief plain reason if possible_emergency is true; else ''."
        )

    @staticmethod
    def _extract_response_text(response: Any) -> str:
        """Safely extract text from a google-genai response object."""
        text = getattr(response, "text", None)
        if isinstance(text, str) and text.strip():
            return text.strip()
        return ""

    @staticmethod
    def _is_unsafe_recommendation(rec: str) -> bool:
        return bool(_DOSAGE_PATTERN.search(rec) or _FORBIDDEN_MED_RE.search(rec))

    def _parse_guidance_response(
        self,
        raw_text: str,
        urgency: UrgencyResult,
    ) -> GuidanceResult | None:
        """Parse and safety-check the model's JSON response."""
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            return None

        if not isinstance(data, dict):
            return None

        explanation = str(data.get("general_explanation", "")).strip()
        when_to_seek = str(data.get("when_to_seek_care", "")).strip()
        raw_recs = data.get("safe_recommendations", [])
        possible_emergency = bool(data.get("possible_emergency", False))
        emergency_reason = str(data.get("emergency_reason", "")).strip()

        if isinstance(raw_recs, list):
            recommendations = [
                str(item).strip() for item in raw_recs if str(item).strip()
            ]
        else:
            recommendations = []

        if not explanation or not recommendations or not when_to_seek:
            return None

        # Safety filter: drop any recommendation containing dosages, drug names, or dosing instructions.
        safe_recommendations = [
            rec for rec in recommendations if not self._is_unsafe_recommendation(rec)
        ]
        if not safe_recommendations:
            safe_recommendations = [
                "Rest, stay hydrated, and track any changes in your symptoms.",
                "Discuss any medicines or treatment questions with a qualified healthcare professional or pharmacist.",
            ]

        # Enforce alignment with both GENERAL GUIDANCE and NEEDS MEDICAL CONSULTATION.
        lower_seek = when_to_seek.lower()
        if urgency.category in {GENERAL_GUIDANCE, NEEDS_MEDICAL_CONSULTATION} and any(
            phrase in lower_seek for phrase in _DOWNGRADE_CARE_PHRASES
        ):
            when_to_seek = urgency.recommended_action

        return GuidanceResult(
            general_explanation=explanation,
            safe_recommendations=safe_recommendations[:5],
            when_to_seek_care=when_to_seek,
            source="gemini",
            model_used=self.model,
            note="Generated with Google Gemini using strict non-diagnostic safety rules.",
            possible_emergency=possible_emergency,
            emergency_reason=emergency_reason,
        )

    @staticmethod
    def _build_fallback_guidance(
        patient: PatientRecord,
        urgency: UrgencyResult,
        note: str,
    ) -> GuidanceResult:
        """Provide clear, safe predefined guidance when Gemini cannot be used."""
        symptoms_summary = ", ".join(patient.symptoms) if patient.symptoms else "your symptoms"

        if urgency.category == NEEDS_MEDICAL_CONSULTATION:
            return GuidanceResult(
                general_explanation=(
                    f"You reported {symptoms_summary} lasting {patient.duration}. "
                    "Because these details met our rule-based medical consultation criteria, "
                    "speaking with a qualified healthcare professional is the safest next step. "
                    "This prototype cannot diagnose the cause of your symptoms."
                ),
                safe_recommendations=[
                    "Write down when your symptoms began, whether they are changing, and any other relevant notes to share with a clinician.",
                    "Rest and avoid strenuous activity until a healthcare professional evaluates your situation.",
                    "Sip water or appropriate fluids regularly to stay hydrated, if you can tolerate fluids.",
                    "Avoid starting unfamiliar prescription medications or unverified remedies without professional advice.",
                ],
                when_to_seek_care=(
                    "Arrange a consultation with a qualified healthcare professional soon. "
                    f"Seek immediate emergency medical care (Rescue {EMERGENCY_CONTACT_RESCUE} or Edhi {EMERGENCY_CONTACT_EDHI}) "
                    "if you develop difficulty breathing, chest pain or pressure, severe bleeding, "
                    "confusion, sudden weakness, or symptoms that rapidly worsen."
                ),
                source="fallback",
                model_used=None,
                note=note,
            )

        # GENERAL GUIDANCE fallback
        return GuidanceResult(
            general_explanation=(
                f"You reported {symptoms_summary} for {patient.duration}. "
                "None of the prototype's emergency or specific consultation rules were triggered. "
                "General supportive care and symptom monitoring are often helpful starting steps "
                "for mild everyday symptoms, though this tool cannot provide a medical diagnosis."
            ),
            safe_recommendations=[
                "Allow yourself adequate rest and avoid overexertion while monitoring how you feel.",
                "Stay hydrated by drinking water regularly throughout the day.",
                "Keep track of whether your symptoms improve, stay the same, or get worse over the next day or two.",
                "Speak with a doctor or pharmacist before taking any new medication, especially if you have other health conditions.",
            ],
            when_to_seek_care=(
                "Consult a qualified healthcare professional if your symptoms persist beyond a few days, "
                "get worse, or interfere with daily activities. Seek immediate emergency care "
                f"(Rescue {EMERGENCY_CONTACT_RESCUE} or Edhi {EMERGENCY_CONTACT_EDHI}) for any "
                "serious warning signs such as trouble breathing, chest pain, or fainting."
            ),
            source="fallback",
            model_used=None,
            note=note,
        )
