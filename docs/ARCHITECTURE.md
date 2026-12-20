# System Architecture: HealthMate AI

## 1. Overview

HealthMate AI uses a modular **Streamlit + SQLite + multi-agent Python architecture**. The frontend is split cleanly into public, authentication, patient, and admin view modules (`views/`), backed by shared security, persistence, reporting, and UI utilities (`utils/`) and a safety-first multi-agent engine (`agents/` + `orchestrator.py`).

```mermaid
flowchart TD
    UI["Streamlit Router (app.py)"] -->|"Public"| PUB["Landing / Common Login / Register (views/)"]
    UI -->|"Cookie + DB Session Verified"| GUARD{"Role Check (SQLite)"}
    GUARD -->|"ADMIN"| ADM["Admin Views: Overview, Patients, Records, Analytics, Profile"]
    GUARD -->|"PATIENT"| PAT["Patient Views: Dashboard, Assessment, History, Profile"]
    ADM --> DB["SQLite (utils/database.py)"]
    PAT --> DB
    PAT --> ORCH["Central Orchestrator (orchestrator.py)"]
    ORCH --> A1["Agent 1: PatientInformationAgent"]
    A1 -->|"valid == False"| ERR["Validation Errors"]
    A1 -->|"Gibberish / unclear"| CLAR_MSG["needs_clarification (no report saved)"]
    A1 -->|"Valid"| A2["Agent 2: UrgencyAssessmentAgent (Rules + Fuzzy + Negation + History)"]
    A2 -->|"EMERGENCY"| EMG["Rule-Specific Local Emergency Protocol (1122 / 115, Gemini Bypassed)"]
    A2 -->|"Non-Emergency"| CA["ClarificationAgent (Optional <=3 Follow-Up Questions)"]
    CA -->|"Continue / Skip"| A3["Agent 3: HealthcareGuidanceAgent"]
    A3 -->|"Configured"| GEM["Google Gemini API (google-genai)"]
    A3 -->|"Missing / Error"| FB["Safe Predefined Fallback"]
    GEM -->|"possible_emergency == true (Escalate Only)"| EMG
    GEM --> REP["Unified Sanitized Report (utils/report.py)"]
    FB --> REP
    EMG --> REP
    REP --> PDF["PDF Generator (utils/pdf_report.py / fpdf2)"]
    REP --> PAT
```

## 2. Module Layout

| Layer | Files | Responsibility |
|---|---|---|
| Entry / Routing | `app.py` | Page config, theme injection, cached `bootstrap_admin_from_env`, cookie/session verification, strict server-side route protection |
| Views | `views/landing.py`, `views/auth_pages.py`, `views/patient_views.py`, `views/admin_views.py` | Minimal public site, common login & registration, patient workflow + optional follow-up questions, separate protected admin dashboard |
| Agents | `agents/patient_agent.py`, `agents/urgency_agent.py`, `agents/clarification_agent.py`, `agents/guidance_agent.py` | Intake validation, rule-based + fuzzy/clause-negation urgency engine, non-emergency clarification questions, guidance + rule-specific emergency protocol + medication filter + safe logging |
| Orchestrator | `orchestrator.py` | Coordinates agents, short-circuits emergencies, returns `needs_clarification` for gibberish, applies escalate-only safety net |
| Utilities | `utils/config.py`, `utils/database.py`, `utils/auth.py`, `utils/session_cookies.py`, `utils/report.py`, `utils/pdf_report.py`, `utils/ui.py` | Env config & Pakistan emergency contacts (`1122`/`115`), SQLite CRUD + `login_attempts` rate limiting + analytics, `scrypt` hashing + password policy, cookie persistence, technical-detail scrubber, PDF export, Sage/Ivory/Forest theme & HTML sanitizer |
| Scripts | `scripts/init_admin.py`, `scripts/check_gemini.py` | Secure masked CLI admin setup and live Gemini connectivity check |

## 3. Database Schema (`data/healthmate.db`)

- **`users`** — `id`, `full_name`, `email UNIQUE COLLATE NOCASE`, `password_hash` (`scrypt`), `role` (`ADMIN`/`PATIENT`), `created_at`
- **`sessions`** — `token_hash` (SHA-256), `user_id` (FK cascade), `created_at`, `expires_at` (24h)
- **`assessments`** — `id`, `user_id` (FK cascade), `patient_name`, `age`, `symptoms_json`, `duration`, `additional_information`, `urgency_category` (`EMERGENCY`/`NEEDS MEDICAL CONSULTATION`/`GENERAL GUIDANCE`), `unified_report_json`, `created_at`
- **`visits`** — `id`, `visitor_hash` (SHA-256 of ephemeral session UUID — no IP/PII), `visited_at`
- **`login_attempts`** — `email PRIMARY KEY`, `failed_count`, `locked_until`, `updated_at` (5 failures -> 15-minute lockout)

## 4. Security & Cookie Session Trade-Off

- **Authentication:** Salted `scrypt` password hashing, constant-time `hmac.compare_digest`, common-password rejection, letter+digit policy, and non-enumerating generic login errors with rate limiting.
- **Authorization:** Every protected page and database method re-verifies the live DB session token and role (`ADMIN` vs `PATIENT`) and record ownership.
- **Cookie Sessions (`utils/session_cookies.py`):** Uses `extra-streamlit-components` `CookieManager` to store an opaque random session token matching the 24-hour DB session expiry (`same_site="lax"`), validated against SQLite on every load and deleted on logout.
  - *Trade-off:* Because Streamlit third-party cookie components execute in client-side iframe JavaScript, they cannot set the browser `HttpOnly` flag or force `Secure` in local HTTP dev environments. Mitigations: the cookie carries only a random opaque token (never a role, user ID, or password), only its SHA-256 hash is stored in SQLite, sessions expire after 24 hours, logout revokes the DB row immediately, and production deployments should always run behind HTTPS.
- **Privacy & Safety:** All Gemini/model/source/agent/trace details are stripped by `utils/report.py` before display, DB storage, or PDF export. Python `logging` records only error class names and generic messages — never keys, headers, or patient text.
- **Escalate-Only Safety Net:** In the single Gemini call, the model also returns `possible_emergency` and `emergency_reason`. If rules said non-emergency but the model flags `possible_emergency: true`, the orchestrator upgrades the case to `EMERGENCY` using the local emergency protocol without revealing the source. The LLM can **only escalate, never downgrade**.
