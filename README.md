# HealthMate AI — Multi-Agent Healthcare Assistance Website

> **Educational Healthcare Assistance:** HealthMate AI is an educational prototype built for a university hackathon. It does not provide medical diagnoses, prescribe medication, or replace professional medical advice. In an emergency, contact **Rescue 1122** or **Edhi 115** immediately (configurable via `.env`).

## Overview

HealthMate AI is a responsive, multi-page healthcare assistance platform built on a safety-first multi-agent architecture (`PatientInformationAgent` → `UrgencyAssessmentAgent` → optional `ClarificationAgent` → `HealthcareGuidanceAgent`) coordinated by `orchestrator.py` and styled in a calm **Sage Green, Ivory, and Forest Green** visual identity.

## Key Features

- **Minimal Public Landing Page (`views/landing.py`)** — Clean top navigation (`Home`, `About`, `How It Works`, `Login`, `Register`), healthcare shield logo, concise hero, purpose summary, 3-step overview, and footer disclaimer.
- **Common Login Page & Automatic Role Detection (`views/auth_pages.py`)** — One shared login page containing only Email Address, Password, Login button, and Register link (no role selectors). The backend verifies credentials in SQLite, enforces login rate limiting (5 failures → 15-minute lockout), stores a 24h DB-backed session cookie, and automatically routes `ADMIN` to the Admin Dashboard and `PATIENT` to the Patient Dashboard.
- **Patient Registration** — Validates name, email, strong password policy (min 8 chars, letter + digit, common-password block), and confirmation; hashes passwords with salted `scrypt`; always assigns `PATIENT`.
- **Patient Dashboard & Workflow (`views/patient_views.py`)** — Personalized dashboard, guided assessment form with skippable non-emergency follow-up questions (`ClarificationAgent`), gibberish/unclear symptom prompt (`needs_clarification`), consent-before-save history, ONE unified sanitized report, branded PDF export (`fpdf2`), and Profile/Account deletion.
- **Protected Admin Dashboard (`views/admin_views.py`)** — Separate sidebar with real SQLite KPIs, anonymous visitor statistics, searchable Patients directory, filterable Assessment Records, live Altair Analytics charts, and Admin Profile.
- **Safety-First Multi-Agent Engine (`agents/`, `orchestrator.py`)** — Expanded emergency rules (self-harm, overdose, seizure, head injury, pregnancy bleeding, hypoglycemia, burns, snake/animal bites, thunderclap headache, GI bleed, meningitis, sudden vision loss, newborn fever), `rapidfuzz` typo tolerance, clause-scoped negation & past-history handling, context-aware fever temperature detection, word-number duration parsing, rule-specific emergency contacts (`1122`/`115`), medication-name/dosage filtering, escalate-only Gemini safety net, and safe Python logging.

## Installation & Environment Configuration

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` (never commit `.env`):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite

# Optional SQLite path
# HEALTHMATE_DB_PATH=data/healthmate.db

# Optional Pakistan emergency contact overrides
# EMERGENCY_CONTACT_RESCUE=1122
# EMERGENCY_CONTACT_EDHI=115
# MENTAL_HEALTH_HELPLINE=
```

## Verify Your Gemini Configuration

Run the standalone check script to verify that your configured `GEMINI_API_KEY` and `GEMINI_MODEL` respond live (never prints the key):

```powershell
.\.venv\Scripts\python.exe scripts\check_gemini.py
```

## Secure Administrator Initialization

Public registration can **never** create `ADMIN` accounts. Create an admin securely with masked password input:

```powershell
.\.venv\Scripts\python.exe scripts\init_admin.py
```

## Running the Application & Tests

```powershell
# Start the website
.\.venv\Scripts\python.exe -m streamlit run app.py

# Run all automated tests (offline, mocked Gemini calls)
.\.venv\Scripts\python.exe -m pytest -v
```

## Documentation

- [Product Requirements Document (PRD)](docs/PRD.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Testing Guide](docs/TESTING.md)
- [Presentation Guide](docs/PRESENTATION.md)

## Known Limitations

- Educational prototype only; **not** clinically validated, HIPAA-compliant, or a medical diagnosis tool.
- Rule-based coverage handles many common warning signs and typos, but **cannot detect every possible medical emergency**.
- English input only; no Urdu / Roman Urdu parsing or Unicode PDF fonts.
- Local SQLite (`data/healthmate.db`) is suited to single-instance deployment; visitor metrics count anonymous session hashes separately from registered patients.
- Cookie persistence via `extra-streamlit-components` cannot set `HttpOnly` inside Streamlit's client-side iframe component (documented in `docs/ARCHITECTURE.md`).
