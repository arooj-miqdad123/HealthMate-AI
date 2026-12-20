# Hackathon Presentation Guide: HealthMate AI

## 1. Problem Statement (30 seconds)
People searching symptoms online often face overwhelming, unverified advice or single-prompt AI chatbots that treat every question the same way—risking delayed emergency care when serious warning signs are present.

## 2. Proposed Solution (30 seconds)
**HealthMate AI** is a safety-first, multi-agent healthcare assistance prototype. It structures basic patient details, runs transparent rule-based urgency checks **before** calling any LLM, and generates calm, non-diagnostic general guidance with a full offline fallback.

## 3. Why Multiple Agents? (45 seconds)
Instead of one monolithic prompt doing everything:
- **Separation of concerns** makes each agent simple, testable, and easy to explain.
- **Deterministic safety beats probabilistic text**: the Urgency Assessment Agent uses transparent Python rules, not an LLM, to classify emergency warning signs.
- **Resilience**: the system still works cleanly if the Gemini API is unconfigured or offline.

## 4. Agent Responsibilities (45 seconds)
1. **Patient Information Agent** — Validates age, symptoms, duration, and optional notes into a structured JSON record without inventing missing facts.
2. **Urgency Assessment Agent** — Evaluates transparent safety rules to classify `EMERGENCY`, `NEEDS MEDICAL CONSULTATION`, or `GENERAL GUIDANCE`.
3. **Healthcare Guidance Agent** — Uses Google Gemini (`google-genai`) with non-diagnostic guardrails, dosage filtering, and safe predefined fallback guidance.
4. **Central Orchestrator** — Coordinates all three agents, records a live trace log, and short-circuits emergencies instantly.

## 5. System Workflow (20 seconds)
`User Input` → `Patient Information Agent` → `Urgency Assessment Agent` →
- If `EMERGENCY`: **Immediate red alert + local protocol (Gemini bypassed)**
- Otherwise: `Healthcare Guidance Agent (Gemini or Safe Fallback)` → `3-Card Results UI`

## 6. Technologies Used
- **Python 3.14.11**
- **Streamlit** (responsive healthcare UI)
- **Google Gemini API (`google-genai`)**
- **`python-dotenv`** (secure env var loading)
- **`pytest`** (unit & integration tests with mocked API calls)

## 7. Live Demonstration Scenarios (90 seconds)
Click the one-click demo buttons on the main screen:
- **Scenario A — General Guidance:** Age `22`, `"Mild headache and tiredness"`, `"1 day"` → Green/teal guidance card + safe self-care tips.
- **Scenario B — Medical Consultation:** Age `35`, `"Persistent fever"`, `"4 days"` → Amber consultation card explaining why professional evaluation is recommended.
- **Scenario C — Emergency:** Age `45`, `"Severe difficulty breathing"`, `"Started recently"` → Prominent red emergency alert shown immediately. Expand the **Multi-Agent Orchestrator Trace** to prove Gemini was bypassed.

## 8. Innovation & Limitations
- **Innovation:** Hybrid rule-based safety gate + LLM guidance + real-time inspectable agent trace + zero-key offline reliability.
- **Limitations:** Educational prototype only; not a medical diagnosis tool; rule-based patterns cover common warning signs and cannot detect every possible emergency; no database or EHR integration.

## 9. Future Improvements
- Multilingual symptom intake and guidance for broader accessibility.
- Clinician-reviewed triage rule sets and structured symptom questionnaires.
- Voice input and accessible screen-reader optimizations.
- Optional exportable visit summary (PDF) for users to bring to a real doctor.
