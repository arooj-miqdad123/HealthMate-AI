"""Central Orchestrator for HealthMate AI.

Coordinates the three specialized healthcare agents in sequence while
enforcing validation and immediate emergency short-circuiting.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from agents.guidance_agent import GuidanceResult, HealthcareGuidanceAgent
from agents.patient_agent import PatientInformationAgent, PatientRecord
from agents.urgency_agent import EMERGENCY, UrgencyAssessmentAgent, UrgencyResult
from utils.config import DISCLAIMER_TEXT


@dataclass
class AgentTraceStep:
    """Audit record capturing one step of inter-agent collaboration."""

    step: int
    agent: str
    status: str  # "ok" | "warning" | "emergency" | "error" | "skipped"
    summary: str
    duration_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "agent": self.agent,
            "status": self.status,
            "summary": self.summary,
            "duration_ms": round(self.duration_ms, 2),
        }


@dataclass
class AssessmentResult:
    """Complete result returned by the HealthMateOrchestrator to the frontend."""

    status: str  # "invalid_input" | "emergency" | "completed"
    patient: PatientRecord
    urgency: UrgencyResult | None = None
    guidance: GuidanceResult | None = None
    trace: list[AgentTraceStep] = field(default_factory=list)
    disclaimer: str = DISCLAIMER_TEXT

    def to_dict(self) -> dict[str, Any]:
        """Serialize the complete multi-agent assessment result."""
        return {
            "status": self.status,
            "patient": self.patient.to_dict(),
            "urgency": self.urgency.to_dict() if self.urgency else None,
            "guidance": self.guidance.to_dict() if self.guidance else None,
            "trace": [step.to_dict() for step in self.trace],
            "disclaimer": self.disclaimer,
        }


class HealthMateOrchestrator:
    """Coordinates Patient Information, Urgency Assessment, and Healthcare Guidance agents."""

    def __init__(
        self,
        patient_agent: PatientInformationAgent | None = None,
        urgency_agent: UrgencyAssessmentAgent | None = None,
        guidance_agent: HealthcareGuidanceAgent | None = None,
    ) -> None:
        self.patient_agent = patient_agent or PatientInformationAgent()
        self.urgency_agent = urgency_agent or UrgencyAssessmentAgent()
        self.guidance_agent = guidance_agent or HealthcareGuidanceAgent()

    def run_assessment(
        self,
        age: Any,
        symptoms: str | list[str] | None,
        duration: str | None,
        additional_information: str | None = "",
    ) -> AssessmentResult:
        """Execute the full multi-agent workflow with emergency short-circuiting.

        Workflow:
        1. Patient Information Agent validates and structures user input.
        2. Invalid input stops immediately with clear validation errors.
        3. Urgency Assessment Agent evaluates transparent rule-based safety rules.
        4. EMERGENCY cases immediately return emergency alert & protocol guidance
           without calling the Gemini API.
        5. Non-emergency cases pass structured data and urgency to the
           Healthcare Guidance Agent and return all three results.
        """
        trace: list[AgentTraceStep] = []

        # Step 1–3: Collect, validate, and structure patient information.
        t0 = time.perf_counter()
        patient_record = self.patient_agent.process(
            age=age,
            symptoms=symptoms,
            duration=duration,
            additional_information=additional_information,
        )
        t1 = (time.perf_counter() - t0) * 1000.0

        # Step 4: Stop early if required information is missing or invalid.
        if not patient_record.valid:
            trace.append(
                AgentTraceStep(
                    step=1,
                    agent=self.patient_agent.name,
                    status="error",
                    summary=f"Validation failed: {'; '.join(patient_record.errors)}",
                    duration_ms=t1,
                )
            )
            trace.append(
                AgentTraceStep(
                    step=2,
                    agent=self.urgency_agent.name,
                    status="skipped",
                    summary="Skipped because patient input was incomplete or invalid.",
                    duration_ms=0.0,
                )
            )
            trace.append(
                AgentTraceStep(
                    step=3,
                    agent=self.guidance_agent.name,
                    status="skipped",
                    summary="Skipped because patient input was incomplete or invalid.",
                    duration_ms=0.0,
                )
            )
            return AssessmentResult(
                status="invalid_input",
                patient=patient_record,
                urgency=None,
                guidance=None,
                trace=trace,
            )

        trace.append(
            AgentTraceStep(
                step=1,
                agent=self.patient_agent.name,
                status="ok",
                summary=(
                    f"Validated age {patient_record.age}, "
                    f"{len(patient_record.symptoms)} symptom(s), "
                    f"duration '{patient_record.duration}'."
                ),
                duration_ms=t1,
            )
        )

        # Step 5–6: Rule-based urgency assessment.
        t2 = time.perf_counter()
        urgency_result = self.urgency_agent.assess(patient_record)
        t3 = (time.perf_counter() - t2) * 1000.0

        # Step 7–8: Immediate EMERGENCY short-circuit (do NOT wait for Gemini).
        if urgency_result.is_emergency or urgency_result.category == EMERGENCY:
            trace.append(
                AgentTraceStep(
                    step=2,
                    agent=self.urgency_agent.name,
                    status="emergency",
                    summary=(
                        f"EMERGENCY triggered: {', '.join(urgency_result.warning_signs)}"
                    ),
                    duration_ms=t3,
                )
            )
            t4 = time.perf_counter()
            emergency_guidance = self.guidance_agent.build_emergency_guidance(
                urgency_result
            )
            t5 = (time.perf_counter() - t4) * 1000.0
            trace.append(
                AgentTraceStep(
                    step=3,
                    agent=self.guidance_agent.name,
                    status="emergency",
                    summary=(
                        "Returned immediate local emergency protocol; "
                        "Gemini API was bypassed."
                    ),
                    duration_ms=t5,
                )
            )
            return AssessmentResult(
                status="emergency",
                patient=patient_record,
                urgency=urgency_result,
                guidance=emergency_guidance,
                trace=trace,
            )

        trace.append(
            AgentTraceStep(
                step=2,
                agent=self.urgency_agent.name,
                status="ok"
                if urgency_result.category == "GENERAL GUIDANCE"
                else "warning",
                summary=f"Classified as {urgency_result.category}.",
                duration_ms=t3,
            )
        )

        # Step 9–10: Non-emergency guidance via Healthcare Guidance Agent.
        t4 = time.perf_counter()
        guidance_result = self.guidance_agent.generate_guidance(
            patient=patient_record,
            urgency=urgency_result,
        )
        t5 = (time.perf_counter() - t4) * 1000.0

        source_label = (
            f"Google Gemini ({guidance_result.model_used})"
            if guidance_result.source == "gemini"
            else "safe local fallback"
        )
        trace.append(
            AgentTraceStep(
                step=3,
                agent=self.guidance_agent.name,
                status="ok",
                summary=f"Generated guidance using {source_label}.",
                duration_ms=t5,
            )
        )

        return AssessmentResult(
            status="completed",
            patient=patient_record,
            urgency=urgency_result,
            guidance=guidance_result,
            trace=trace,
        )
