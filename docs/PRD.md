# Product Requirements Document (PRD): HealthMate AI

## 1. Product Summary

**HealthMate AI** is an educational, multi-agent healthcare assistance prototype built for a two-day undergraduate Agentic AI hackathon. It collects basic user-reported symptom information, runs a transparent rule-based urgency safety check, and presents calm, understandable general healthcare guidance.

## 2. Target Users

- **Hackathon judges & faculty** evaluating multi-agent design, safety-first AI engineering, and clean software architecture.
- **Students & general users** exploring how structured intake and rule-based safety gates can make AI health assistants safer and more transparent.

## 3. Core Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| FR-1 | Collect patient age, symptoms, symptom duration, and optional additional information | Implemented |
| FR-2 | Validate inputs strictly without inventing missing patient details | Implemented |
| FR-3 | Structure valid patient data into a standard JSON-serializable record | Implemented |
| FR-4 | Classify urgency with transparent Python rules into `EMERGENCY`, `NEEDS MEDICAL CONSULTATION`, or `GENERAL GUIDANCE` | Implemented |
| FR-5 | Immediately display a prominent red emergency alert and bypass Gemini for `EMERGENCY` cases | Implemented |
| FR-6 | Prevent AI-generated guidance from downgrading or contradicting urgency results | Implemented |
| FR-7 | Generate plain-language, non-diagnostic guidance via `google-genai` when configured | Implemented |
| FR-8 | Provide safe predefined fallback guidance when no API key is configured or the API fails | Implemented |
| FR-9 | Provide a Reset/Clear action, validation messages, loading spinner, and footer disclaimer | Implemented |
| FR-10 | Provide one-click demonstration scenarios (A: General, B: Consultation, C: Emergency) | Implemented |

## 4. Safety & Privacy Requirements

- Never claim to diagnose diseases or be medically validated.
- Never prescribe medications, dosages, or individualized treatment plans.
- Never rely on an LLM as the sole decision-maker for emergency detection.
- Never hardcode, log, or display the Gemini API key.
- Minimize patient data sent to external APIs (age, symptoms, duration, optional brief note only).
- Do not store patient data in a database or require user accounts.

## 5. Out of Scope / Limitations

- This prototype is **not** a clinical decision support system or certified medical device.
- The rule-based urgency module covers common example warning signs and **cannot detect every medical emergency**.
- Free-text symptom parsing relies on keyword/regex matching rather than full clinical NLP.
- No database, authentication, electronic health record integration, or deployment pipeline is included.
