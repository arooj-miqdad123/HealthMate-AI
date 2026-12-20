# System Architecture: HealthMate AI

## 1. Overview

HealthMate AI uses a lightweight, modular **multi-agent architecture** in pure Python. Rather than asking one LLM prompt to collect data, assess risk, and write advice all at once, responsibilities are split across **three specialized agent classes** coordinated by a **central orchestrator**.

```mermaid
flowchart TD
    UI["Streamlit Frontend (app.py)"] -->|"age, symptoms, duration, notes"| ORCH["Central Orchestrator (orchestrator.py)"]
    ORCH -->|"Step 1-3"| A1["Agent 1: PatientInformationAgent"]
    A1 -->|"PatientRecord"| ORCH
    ORCH -->|"valid == False"| ERR["Validation Errors returned to UI"]
    ORCH -->|"Step 5-6: valid == True"| A2["Agent 2: UrgencyAssessmentAgent"]
    A2 -->|"UrgencyResult"| ORCH
    ORCH -->|"Step 7-8: EMERGENCY"| EMG["Immediate Emergency Alert + Local Protocol (Gemini Bypassed)"]
    ORCH -->|"Step 9: Non-Emergency"| A3["Agent 3: HealthcareGuidanceAgent"]
    A3 -->|"If API key configured"| GEM["Google Gemini API (google-genai)"]
    A3 -->|"If missing / error"| FB["Safe Predefined Fallback"]
    GEM --> A3
    FB --> A3
    A3 -->|"GuidanceResult"| ORCH
    EMG --> UI
    ORCH -->|"AssessmentResult + Workflow Trace"| UI
```

## 2. Components

### Central Orchestrator (`orchestrator.py` — `HealthMateOrchestrator`)
- Owns the end-to-end assessment workflow (`run_assessment`).
- Records a real-time `AgentTraceStep` audit log (agent name, status, summary, elapsed milliseconds).
- Stops immediately on invalid inputs (`status="invalid_input"`).
- Short-circuits immediately on emergency detections (`status="emergency"`) so the Gemini API is never called and emergency warnings can never be delayed or downgraded.

### Agent 1: Patient Information Agent (`agents/patient_agent.py`)
- Class: `PatientInformationAgent`
- Output: `PatientRecord` dataclass (`age`, `symptoms`, `duration`, `additional_information`, `valid`, `errors`, `missing_fields`).
- Normalizes symptom text by splitting on commas, semicolons, newlines, and standalone `"and"`, deduplicating while preserving order.
- Provides `to_minimal_payload()` so only minimized, non-identifying fields are forwarded to the Guidance Agent.

### Agent 2: Urgency Assessment Agent (`agents/urgency_agent.py`)
- Class: `UrgencyAssessmentAgent`
- Rules live in readable, frozen `SafetyRule` tuples: `EMERGENCY_RULES` and `CONSULTATION_RULES`.
- Evaluates priority strictly in order:
  1. **EMERGENCY** — Severe breathing difficulty, chest pain/pressure, unconsciousness/inability to wake, severe uncontrolled bleeding, sudden signs of stroke, severe allergic reaction/throat swelling.
  2. **NEEDS MEDICAL CONSULTATION** — Persistent/high fever, severe/worsening pain, persistent symptoms, possible infection signs, prolonged duration (`>= 3 days`, weeks, months), fever in very young children (`age <= 2`).
  3. **GENERAL GUIDANCE** — Reported symptoms that do not trigger the rules above.
- Includes light negation awareness (e.g., `"no chest pain"` does not trigger a false emergency alarm) and returns exact matched rule metadata for explainability.

### Agent 3: Healthcare Guidance Agent (`agents/guidance_agent.py`)
- Class: `HealthcareGuidanceAgent`
- Uses the modern `google-genai` SDK (`genai.Client`) with `system_instruction` and JSON output mode (`response_mime_type="application/json"`).
- Applies a local post-processing safety check that strips specific medication dosage patterns (`mg`, `ml`, `mcg`, `tablets`, etc.) and enforces non-contradictory `when_to_seek_care` messaging.
- If `urgency.is_emergency` is `True`, even direct calls return `build_emergency_guidance()` locally and never invoke Gemini.
- If no API key is configured, the API fails, or the response is malformed, returns safe predefined fallback guidance (`source="fallback"`).

### Configuration & Security (`utils/config.py`)
- Uses `python-dotenv` to load `.env`.
- Rejects blank or placeholder keys like `"your_gemini_api_key_here"`.
- Never prints, logs, or renders the API key in the UI.

## 3. Data Flow Summary

1. User enters data in `app.py` (or clicks Scenario A, B, or C) and clicks **Assess My Health**.
2. `HealthMateOrchestrator` invokes `PatientInformationAgent.process(...)`.
3. Valid `PatientRecord` flows to `UrgencyAssessmentAgent.assess(patient_record)`.
4. If `EMERGENCY`, the orchestrator calls `guidance_agent.build_emergency_guidance(urgency)` locally and returns immediately.
5. Otherwise, `HealthMateOrchestrator` invokes `HealthcareGuidanceAgent.generate_guidance(patient_record, urgency)`.
6. `app.py` renders three separate visual cards plus an expandable workflow trace and structured JSON view.
