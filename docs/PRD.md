# Product Requirements Document (PRD): HealthMate AI

## 1. Product Summary

**HealthMate AI** is an educational, multi-agent healthcare assistance web application built for a university hackathon. It provides a clean public website, secure role-based accounts (`PATIENT` and `ADMIN`), a guided symptom assessment workflow powered by specialized Python agents and Google Gemini (internal backend only), one unified patient-facing report with downloadable PDF export, assessment history with consent, and a live SQLite-backed Admin Dashboard with analytics.

## 2. Target Users

- **Patients / General Users** seeking structured symptom intake, clear urgency awareness, and calm, non-diagnostic general healthcare guidance with private history and PDF downloads.
- **Administrators** monitoring registered patients, authorized assessment records, urgency breakdowns, system analytics, and anonymous visitor statistics.
- **Hackathon Judges & Faculty** evaluating multi-agent architecture, safety-first AI engineering, security, and UI/UX polish.

## 3. Core Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| FR-1 | Minimal public landing page with top navigation (`Home`, `About`, `How It Works`, `Login`, `Register`) and healthcare shield logo | Implemented |
| FR-2 | Patient registration with email validation, strong password policy (8+ chars, letter + digit, common-password block), and salted `scrypt` hashing | Implemented |
| FR-3 | Single common Login page (no role selector) with automatic DB-based role detection and redirection (`PATIENT` / `ADMIN`) | Implemented |
| FR-4 | Login rate limiting (5 failed attempts -> 15-minute lockout) and persistent cookie sessions (validated against SQLite) | Implemented |
| FR-5 | Protected Patient Dashboard, New Health Assessment form, consent-before-save History, PDF downloads (`fpdf2`), and Profile/Account Deletion | Implemented |
| FR-6 | Protected Admin Dashboard (`Overview`, `Patients`, `Assessment Records`, `Analytics`, `Admin Profile`) with search, filters, and Altair charts | Implemented |
| FR-7 | Multi-agent engine: `PatientInformationAgent` → `UrgencyAssessmentAgent` (exact regex + combo + fuzzy typo + negation/history + gibberish check) → optional `ClarificationAgent` → `HealthcareGuidanceAgent` | Implemented |
| FR-8 | Immediate `EMERGENCY` bypass (never calls Gemini or asks follow-up questions) with rule-specific guidance and Rescue `1122` / Edhi `115` contacts | Implemented |
| FR-9 | Escalate-only Gemini safety net (`possible_emergency` boolean) and strengthened medication-name / dosage filtering | Implemented |
| FR-10 | Strict patient-facing privacy: zero exposure of Gemini, model names, API status, fallback flags, agent names, or traces | Implemented |

## 4. Safety & Privacy Requirements

- Never claim to diagnose diseases, replace qualified clinicians, or be clinically validated / HIPAA-compliant.
- Never prescribe medications, recommend specific drug names, or provide dosages/schedules.
- When unsure, escalate — never downgrade. Emergency warnings always override ordinary AI guidance.
- Never hardcode, log, or display API keys, passwords, headers, or patient text in logs.
- Enforce role-based authorization and record ownership in both the UI router and SQLite layer.
- Store assessments only with explicit patient consent and allow patients to delete records or their entire account.

## 5. Known Limitations

- Educational prototype only; **not** a certified medical device or clinical decision support system.
- Rule-based safety checks cover a broad set of common warning signs and typos, **not every possible medical emergency**.
- English input only.
- SQLite (`data/healthmate.db`) is designed for single-instance deployment; browser-session visitor metrics are anonymous session hashes distinct from registered patients.
