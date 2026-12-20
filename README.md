# HealthMate AI — Multi-Agent Healthcare Assistance Website

> **Educational Healthcare Assistance:** HealthMate AI is an educational prototype built for a university hackathon. It does not provide medical diagnoses, prescribe medication, or replace professional medical advice. In an emergency, contact local emergency services immediately.

## Overview

HealthMate AI is a responsive, multi-page healthcare assistance platform built on the existing three-agent architecture (`Patient Information Agent` → `Urgency Assessment Agent` → `Healthcare Guidance Agent`) coordinated by a central orchestrator and styled in a calm **Sage Green, Ivory, and Forest Green** visual identity.

## Key Features

- **Public Website & Landing Page (`views/landing.py`)** — Navigation bar, `"Your Health, Our Priority"` hero, About Us, How It Works, Key Features, Benefits, medical disclaimer, and footer.
- **Common Login Page & Automatic Role Detection (`views/auth_pages.py`)** — One shared login page containing only Email Address, Password, Login button, and Register link (no role dropdowns or separate Admin/Patient login pages). The backend verifies credentials in SQLite and automatically routes `ADMIN` to the Admin Dashboard and `PATIENT` to the Patient Dashboard.
- **Patient Registration** — Validates name, email, password (min 8 characters), and confirmation; prevents duplicates; hashes passwords with salted `scrypt`; always assigns the `PATIENT` role.
- **Patient Dashboard & Workflow (`views/patient_views.py`)** — Personalized dashboard, New Health Assessment form with storage consent, ONE unified assessment report (with zero Gemini, model, API, or internal agent exposure), Assessment History (view, PDF download, delete with confirmation), and Profile management (update + permanent account deletion).
- **Protected Admin Dashboard (`views/admin_views.py`)** — Separate sidebar layout with live database-driven Overview KPIs, separate privacy-conscious Website Visitor Statistics, searchable Patients directory & details, filterable Assessment Records (urgency category, date range, name, email), real Altair Analytics charts (daily, weekly, monthly, urgency distribution, registration trends), and Admin Profile.
- **Internal Multi-Agent Engine (`agents/`, `orchestrator.py`)** — Preserves the existing three-agent architecture, Google Gemini integration (`google-genai`), dosage filtering, safe fallback, and immediate emergency short-circuiting.
- **PDF Report Download (`utils/pdf_report.py`)** — Generates clean, branded PDFs using `fpdf2` strictly from the sanitized unified report.
- **SQLite Persistence (`utils/database.py`)** — Built-in `sqlite3` database stored at `data/healthmate.db` (ignored by Git) with foreign key enforcement, parameterized queries, and DB-backed session tokens.

## Technology Stack

- **Python** 3.14
- **Streamlit** (frontend UI)
- **Google Gemini API** via `google-genai` (internal backend guidance only)
- **SQLite** via Python stdlib `sqlite3`
- **`fpdf2`** (PDF generation)
- **`pandas` & `altair`** (real-time analytics charts)
- **`python-dotenv`** (environment configuration)
- **`pytest`** (automated unit, security, database, and UI tests)

## Visual Theme (Approved Palette)

| Token | Hex |
|---|---|
| Main Background / Ivory | `#F5F4EC` |
| Primary Forest Green | `#355747` |
| Sage Green | `#A8B8A0` |
| White Cards | `#FFFFFF` |
| Main Text | `#26352D` |
| Secondary Text | `#718477` |
| Borders | `#DCE4DA` |
| Emergency Red | `#B83232` |
| Consultation Amber | `#A66B20` |
| General Guidance | `#355747` |

## Database Schema

Stored by default at `data/healthmate.db` (configurable via `HEALTHMATE_DB_PATH`):

- **`users`**: `id`, `full_name`, `email` (UNIQUE NOCASE), `password_hash` (salted `scrypt`), `role` (`ADMIN` or `PATIENT`), `created_at`
- **`sessions`**: `token_hash` (SHA-256), `user_id` (FK → `users.id` ON DELETE CASCADE), `created_at`, `expires_at`
- **`assessments`**: `id`, `user_id` (FK → `users.id` ON DELETE CASCADE), `patient_name`, `age`, `symptoms_json`, `duration`, `additional_information`, `urgency_category`, `unified_report_json` (sanitized report only), `created_at`
- **`visits`**: `id`, `visitor_hash` (SHA-256 of ephemeral session UUID — no IP/PII), `visited_at`

## Installation & Environment Configuration

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` (keep `.env` private — it is listed in `.gitignore`):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite

# Optional SQLite path
# HEALTHMATE_DB_PATH=data/healthmate.db
```

## Secure Administrator Initialization

Public registration can **never** create `ADMIN` accounts. Initialize an administrator securely via CLI (password input is masked and never echoed):

```powershell
.\.venv\Scripts\python.exe scripts\init_admin.py
```

Or supply protected environment variables (`HEALTHMATE_ADMIN_NAME`, `HEALTHMATE_ADMIN_EMAIL`, `HEALTHMATE_ADMIN_PASSWORD`) at startup without hardcoding credentials in source code.

## Running the Application

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL shown in the terminal (typically `http://localhost:8501`).

## Authentication & Role-Based Flow

1. **Patient Registration** (`/ ?page=register`) creates a `PATIENT` account with a salted `scrypt` password hash.
2. **Common Login** (`?page=login`) accepts only Email Address and Password.
3. The backend checks credentials against SQLite, reads the account's actual `role`, creates a persisted session token in `sessions`, and automatically redirects:
   - `ADMIN` → `?page=admin_overview`
   - `PATIENT` → `?page=patient_dashboard`
4. Every protected route and database query re-verifies the session token and live database role. Direct URL access by a `PATIENT` to any `admin_*` page is blocked and redirected to `patient_dashboard`.

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

*(Note: invoke with `python -m pytest` so the project root is on `sys.path`.)*

## Privacy & Medical Limitations

- All backend AI metadata (provider, model name, response source, fallback flags, internal agent names, and orchestration traces) is hidden from the patient-facing UI, saved report JSON, and PDF downloads.
- Emergency cases bypass Gemini immediately and display urgent guidance without delay.
- Visitor statistics track anonymous, ephemeral session token hashes — they are distinct from registered patient counts and are not persistent cross-device analytics.
- This project is **not** HIPAA-compliant, clinically certified, or a substitute for professional medical care.
