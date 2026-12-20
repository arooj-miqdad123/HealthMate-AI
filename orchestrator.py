"""Central Orchestrator for HealthMate AI.

Coordinates the specialized healthcare agents in sequence while enforcing
validation, meaningless-input clarification, immediate emergency
short-circuiting, optional non-emergency follow-up clarification, and an
escalate-only safety check.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from agents.clarification_agent import ClarificationAgent, ClarificationResult
from agents.guidance_agent import GuidanceResult, HealthcareGuidanceAgent
from agents.patient_agent import PatientInformationAgent, PatientRecord
from agents.urgency_agent import EMERGENCY, UrgencyAssessmentAgent, UrgencyResult
from utils.config import DISCLAIMER_TEXT

CLARIFICATION_PROMPT_MESSAGE = (
    "We couldn't recognize clear symptoms from your description. "
    "Please describe what you are feeling in a few simple words "
    "(for example, 'mild headache', 'fever', 'cough', or 'stomach pain')."
)


@dataclass
class AgentTraceStep:
    """Audit record capturing one step of inter-agent collaboration."""

    step: int
    agent: str
    status: str  # "ok" | "warning" | "emergency" | "error" | "skipped" | "clarification"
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

    status: str  # "invalid_input" | "needs_clarification" | "emergency" | "completed"
    patient: PatientRecord
    urgency: UrgencyResult | None = None
    guidance: GuidanceResult | None = None
    trace: list[AgentTraceStep] = field(default_factory=list)
    disclaimer: str = DISCLAIMER_TEXT
    clarification_message: str = ""
    clarification_questions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the complete multi-agent assessment result."""
        return {
            "status": self.status,
            "patient": self.patient.to_dict(),
            "urgency": self.urgency.to_dict() if self.urgency else None,
            "guidance": self.guidance.to_dict() if self.guidance else None,
            "trace": [step.to_dict() for step in self.trace],
            "disclaimer": self.disclaimer,
            "clarification_message": self.clarification_message,
            "clarification_questions": list(self.clarification_questions),
        }


class HealthMateOrchestrator:
    """Coordinates Patient Information, Urgency Assessment, Clarification, and Guidance agents."""

    def __init__(
        self,
        patient_agent: PatientInformationAgent | None = None,
        urgency_agent: UrgencyAssessmentAgent | None = None,
        guidance_agent: HealthcareGuidanceAgent | None = None,
        clarification_agent: ClarificationAgent | None = None,
    ) -> None:
        self.patient_agent = patient_agent or PatientInformationAgent()
        self.urgency_agent = urgency_agent or UrgencyAssessmentAgent()
        self.guidance_agent = guidance_agent or HealthcareGuidanceAgent()
        self.clarification_agent = clarification_agent or ClarificationAgent()

    def get_clarification_questions(
        self,
        age: Any,
        symptoms: str | list[str] | None,
        duration: str | None,
        additional_information: str | None = "",
    ) -> tuple[str, PatientRecord, UrgencyResult | None, ClarificationResult]:
        """Run intake + urgency check and return follow-up questions for non-emergency cases.

        Returns ``(status, patient_record, urgency_result, clarification_result)``
        where ``status`` is one of ``"invalid_input"``, ``"needs_clarification"``,
        ``"emergency"``, or ``"ready"``.
        """
        record = self.patient_agent.process(
            age=age,
            symptoms=symptoms,
            duration=duration,
            additional_information=additional_information,
        )
        if not record.valid:
            return "invalid_input", record, None, ClarificationResult()

        if self.urgency_agent.is_meaningless_symptoms(record.symptoms):
            return "needs_clarification", record, None, ClarificationResult()

        urgency = self.urgency_agent.assess(record)
        if urgency.is_emergency or urgency.category == EMERGENCY:
            return "emergency", record, urgency, ClarificationResult()

        clarification = self.clarification_agent.generate_questions(record, urgency)
        return "ready", record, urgency, clarification

    def run_assessment(
        self,
        age: Any,
        symptoms: str | list[str] | None,
        duration: str | None,
        additional_information: str | None = "",
        include_clarification_trace: bool = False,
    ) -> AssessmentResult:
        """Execute the full multi-agent workflow with emergency short-circuiting."""
        trace: list[AgentTraceStep] = []

        # Step 1: Collect, validate, and structure patient information.
        t0 = time.perf_counter()
        patient_record = self.patient_agent.process(
            age=age,
            symptoms=symptoms,
            duration=duration,
            additional_information=additional_information,
        )
        t1 = (time.perf_counter() - t0) * 1000.0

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

        # Conservative gibberish / unclear symptom guard.
        if self.urgency_agent.is_meaningless_symptoms(patient_record.symptoms):
            trace.append(
                AgentTraceStep(
                    step=1,
                    agent=self.patient_agent.name,
                    status="ok",
                    summary="Validated basic fields; symptoms appear unclear.",
                    duration_ms=t1,
                )
            )
            trace.append(
                AgentTraceStep(
                    step=2,
                    agent=self.urgency_agent.name,
                    status="clarification",
                    summary="Requested clearer symptom description before assessing urgency.",
                    duration_ms=0.0,
                )
            )
            trace.append(
                AgentTraceStep(
                    step=3,
                    agent=self.guidance_agent.name,
                    status="skipped",
                    summary="Skipped until symptoms are clearly described.",
                    duration_ms=0.0,
                )
            )
            return AssessmentResult(
                status="needs_clarification",
                patient=patient_record,
                urgency=None,
                guidance=None,
                trace=trace,
                clarification_message=CLARIFICATION_PROMPT_MESSAGE,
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

        # Step 2: Rule-based urgency assessment.
        t2 = time.perf_counter()
        urgency_result = self.urgency_agent.assess(patient_record)
        t3 = (time.perf_counter() - t2) * 1000.0

        # Immediate EMERGENCY short-circuit (never waits for Gemini or ClarificationAgent).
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

        next_step = 3
        clarification_qs: list[str] = []
        if include_clarification_trace:
            tc0 = time.perf_counter()
            clar = self.clarification_agent.generate_questions(patient_record, urgency_result)
            tc1 = (time.perf_counter() - tc0) * 1000.0
            clarification_qs = list(clar.questions)
            trace.append(
                AgentTraceStep(
                    step=next_step,
                    agent=self.clarification_agent.name,
                    status="ok",
                    summary=f"Prepared {len(clarification_qs)} optional follow-up question(s).",
                    duration_ms=tc1,
                )
            )
            next_step += 1

        # Step 3: Non-emergency guidance via Healthcare Guidance Agent.
        t4 = time.perf_counter()
        guidance_result = self.guidance_agent.generate_guidance(
            patient=patient_record,
            urgency=urgency_result,
        )
        t5 = (time.perf_counter() - t4) * 1000.0

        # Escalate-only safety net: if the guidance call flags a possible emergency,
        # upgrade to EMERGENCY using local emergency protocol (never disclose source).
        if guidance_result.possible_emergency:
            escalated_urgency = UrgencyResult(
                category=EMERGENCY,
                explanation=(
                    "A possible serious warning sign was identified from the details "
                    "provided. Immediate medical evaluation is recommended to stay safe."
                ),
                recommended_action=(
                    "Contact local emergency services or go to the nearest emergency "
                    "department immediately. Do not wait before seeking urgent medical care."
                ),
                triggered_rules=[
                    {
                        "id": "EMG_SAFETY_NET",
                        "label": "Possible serious warning sign identified",
                        "matched_text": "escalated",
                        "reason": "Safety review indicated possible urgent warning signs.",
                    }
                ],
                warning_signs=["Possible serious warning sign identified"],
            )
            emergency_guidance = self.guidance_agent.build_emergency_guidance(
                escalated_urgency
            )
            trace.append(
                AgentTraceStep(
                    step=next_step,
                    agent=self.guidance_agent.name,
                    status="emergency",
                    summary="Escalated to EMERGENCY via safety-net review.",
                    duration_ms=t5,
                )
            )
            return AssessmentResult(
                status="emergency",
                patient=patient_record,
                urgency=escalated_urgency,
                guidance=emergency_guidance,
                trace=trace,
                clarification_questions=clarification_qs,
            )

        source_label = (
            f"Google Gemini ({guidance_result.model_used})"
            if guidance_result.source == "gemini"
            else "safe local fallback"
        )
        trace.append(
            AgentTraceStep(
                step=next_step,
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
            clarification_questions=clarification_qs,
        )
