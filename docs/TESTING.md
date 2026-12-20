# Testing Guide & Test Cases: HealthMate AI

## 1. Testing Methodology

HealthMate AI uses **pytest** for automated unit, security, persistence, regression, and Streamlit UI testing. All Gemini API calls are mocked, so the full suite runs deterministically and **offline with no API key required**.

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## 2. Test Modules (9 Files)

1. **`tests/test_patient_agent.py`** — Intake validation (valid record, missing/out-of-range/non-numeric age, empty symptoms, missing duration, no invented optional text, minimal payload).
2. **`tests/test_urgency_agent.py`** — Core urgency checks (breathing difficulty, chest pain, stroke signs, unconsciousness/bleeding/allergy, persistent fever, prolonged duration, general guidance, emergency override, negation, invalid record guard).
3. **`tests/test_guidance_agent.py`** — Guidance generation (mocked Gemini JSON, missing key fallback, API error fallback without secret leakage, malformed JSON fallback, dosage filtering, emergency Gemini bypass).
4. **`tests/test_orchestrator.py`** — Multi-agent orchestration (full non-emergency path, invalid input short-circuit, emergency short-circuit bypassing Gemini, consultation fallback, offline execution).
5. **`tests/test_auth_and_security.py`** — Salted `scrypt` password hashing, registration validation & duplicate blocking, common login auto role detection & redirection, session revocation on logout, RBAC & cross-patient ownership blocking, non-promoting env admin bootstrap.
6. **`tests/test_database_and_analytics.py`** — Disk persistence across DB re-open, KPI stats (today/week/month/urgency/new regs), separate anonymous visitor counts, patient search without password hashes, assessment filters (urgency, date range, name/email), analytics series, cascading account deletion.
7. **`tests/test_report_pdf_and_ui.py`** — Unified report & PDF privacy checks (zero Gemini/agent/model/trace leakage), `AppTest` checks for landing page, no role selectors on common login, no broken HTML indentation, direct URL protection for logged-out and `PATIENT` users hitting `admin_*`, empty history state, and all admin subpages.
8. **`tests/test_safety_and_regression.py`** — Parametrized 18-case regression table (chest pain, typos like `cant breath`/`chest pian`/`shortnes of breath`/`unconcious`, self-harm, overdose, seizure, head injury, pregnancy bleeding, diabetic hypoglycemia, negation lists & clause splits, `BP 110/70`/`pulse 105` non-triggers, past-history stroke, word-number durations, hours non-prolonged, gibberish `needs_clarification`, infant & elderly fever), rule-specific emergency guidance (`1122`/`115`, self-harm, overdose, seizure), PDF emergency contacts, Gemini escalate-only safety net, Gemini failure preserving rule result, and medicine-name/downgrade filtering.
9. **`tests/test_clarification_and_security.py`** — Strong password policy (letter + digit + common password rejection), login rate limiting (5 failures → 15-minute lockout, generic messages, expiry, reset on success, no email enumeration), and `ClarificationAgent` question generation, emergency bypass, gibberish handling, and optional trace step.

## 3. Live Gemini Model Check (Optional, Manual)

To confirm your `.env` `GEMINI_API_KEY` and `GEMINI_MODEL` respond live without printing secrets:

```powershell
.\.venv\Scripts\python.exe scripts\check_gemini.py
```
