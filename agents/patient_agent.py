"""Agent 1: Patient Information Agent.

Collects, validates, normalizes, and structures user-provided patient
information without inventing missing details or requesting unnecessary
sensitive personal data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

MIN_AGE = 0
MAX_AGE = 120


@dataclass
class PatientRecord:
    """Structured output produced by the Patient Information Agent."""

    age: int | None
    symptoms: list[str]
    duration: str
    additional_information: str
    valid: bool
    errors: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return the core structured dictionary representation."""
        data: dict[str, Any] = {
            "age": self.age,
            "symptoms": list(self.symptoms),
            "duration": self.duration,
            "additional_information": self.additional_information,
            "valid": self.valid,
        }
        if not self.valid:
            data["errors"] = list(self.errors)
        return data

    def to_minimal_payload(self) -> dict[str, Any]:
        """Return the minimized data payload safe to share with the Guidance Agent."""
        return {
            "age": self.age,
            "symptoms": list(self.symptoms),
            "duration": self.duration,
            "additional_information": self.additional_information,
        }


class PatientInformationAgent:
    """Validates and structures basic patient information."""

    name: str = "Patient Information Agent"
    role: str = "Collects, validates, and organizes reported patient details."

    def process(
        self,
        age: Any,
        symptoms: str | list[str] | None,
        duration: str | None,
        additional_information: str | None = "",
    ) -> PatientRecord:
        """Validate raw user inputs and return a structured PatientRecord."""
        errors: list[str] = []
        missing_fields: list[str] = []

        parsed_age = self._validate_age(age, errors, missing_fields)
        parsed_symptoms = self._validate_and_parse_symptoms(
            symptoms, errors, missing_fields
        )
        parsed_duration = self._validate_duration(duration, errors, missing_fields)
        cleaned_additional = self._clean_optional_text(additional_information)

        return PatientRecord(
            age=parsed_age,
            symptoms=parsed_symptoms,
            duration=parsed_duration,
            additional_information=cleaned_additional,
            valid=len(errors) == 0,
            errors=errors,
            missing_fields=missing_fields,
        )

    def _validate_age(
        self,
        age: Any,
        errors: list[str],
        missing_fields: list[str],
    ) -> int | None:
        """Validate patient age without assuming or inventing a value."""
        if age is None or (isinstance(age, str) and not age.strip()):
            missing_fields.append("age")
            errors.append("Patient age is required.")
            return None

        if isinstance(age, bool):
            errors.append("Patient age must be a valid whole number between 0 and 120.")
            return None

        if isinstance(age, float):
            if not age.is_integer():
                errors.append("Patient age must be a whole number (no decimals).")
                return None
            value = int(age)
        elif isinstance(age, int):
            value = age
        elif isinstance(age, str):
            stripped = age.strip()
            if not re.fullmatch(r"-?\d+", stripped):
                errors.append(
                    "Patient age must be a valid whole number between 0 and 120."
                )
                return None
            value = int(stripped)
        else:
            errors.append("Patient age must be a valid whole number between 0 and 120.")
            return None

        if value < MIN_AGE or value > MAX_AGE:
            errors.append(
                f"Patient age must be between {MIN_AGE} and {MAX_AGE} years."
            )
            return None

        return value

    def _validate_and_parse_symptoms(
        self,
        symptoms: str | list[str] | None,
        errors: list[str],
        missing_fields: list[str],
    ) -> list[str]:
        """Normalize reported symptoms into a clean deduplicated list."""
        if symptoms is None:
            missing_fields.append("symptoms")
            errors.append("Please enter at least one reported symptom.")
            return []

        raw_items: list[str]
        if isinstance(symptoms, list):
            raw_items = [str(item) for item in symptoms]
        elif isinstance(symptoms, str):
            if not symptoms.strip():
                missing_fields.append("symptoms")
                errors.append("Please enter at least one reported symptom.")
                return []
            # Split on commas, semicolons, newlines, or standalone "and".
            parts = re.split(r"[,;\n]+|\s+\band\b\s+", symptoms, flags=re.IGNORECASE)
            raw_items = parts
        else:
            errors.append("Symptoms must be provided as text.")
            return []

        normalized: list[str] = []
        seen: set[str] = set()
        for item in raw_items:
            cleaned = re.sub(r"\s+", " ", item).strip(" .-\t")
            cleaned = cleaned.lower()
            # Ensure the token contains meaningful alphanumeric characters.
            if not cleaned or not re.search(r"[a-z0-9]", cleaned):
                continue
            if cleaned not in seen:
                seen.add(cleaned)
                normalized.append(cleaned)

        if not normalized:
            missing_fields.append("symptoms")
            errors.append("Please enter at least one meaningful symptom description.")
            return []

        return normalized

    def _validate_duration(
        self,
        duration: str | None,
        errors: list[str],
        missing_fields: list[str],
    ) -> str:
        """Validate symptom duration text."""
        if duration is None or not str(duration).strip():
            missing_fields.append("duration")
            errors.append(
                "Please specify how long the symptoms have lasted (for example, '2 days')."
            )
            return ""

        cleaned = re.sub(r"\s+", " ", str(duration)).strip()
        if not re.search(r"[a-z0-9]", cleaned, flags=re.IGNORECASE):
            missing_fields.append("duration")
            errors.append(
                "Symptom duration must contain a meaningful time description."
            )
            return ""

        return cleaned

    @staticmethod
    def _clean_optional_text(text: str | None) -> str:
        """Clean optional free-text input without inventing missing details."""
        if text is None:
            return ""
        return re.sub(r"\s+", " ", str(text)).strip()
