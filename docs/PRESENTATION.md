# Hackathon Presentation Guide: HealthMate AI

## 1. Problem Statement (30 seconds)
People searching symptoms online often encounter overwhelming, unverified advice or single-prompt chatbots that risk delaying emergency care when serious warning signs are present.

## 2. Proposed Solution (30 seconds)
**HealthMate AI** is a safety-first, multi-agent healthcare assistance web app featuring a minimal public landing page, one common role-detecting login page, private Patient Dashboard with PDF reports and history, and a live SQLite-backed Admin Dashboard with analytics.

## 3. Multi-Agent Architecture (45 seconds)
1. **Patient Information Agent** — Validates age, symptoms, duration, and notes without inventing missing facts.
2. **Urgency Assessment Agent** — Evaluates transparent safety rules, typo-tolerant fuzzy matching (`rapidfuzz`), clause-level negation & past-history detection, context-aware temperature checks, and gibberish detection.
3. **Clarification Agent** — Asks up to 3 skippable follow-up questions for non-emergency cases when helpful details are missing.
4. **Healthcare Guidance Agent** — Uses Google Gemini (`google-genai`) internally with medication/dosage filtering, an escalate-only safety net, and rule-specific local emergency guidance (`1122` / `115`).
5. **Central Orchestrator** — Coordinates all agents, bypasses Gemini immediately on emergencies, and produces one unified, sanitized report (zero AI/model/agent metadata shown to patients).

## 4. Security & Product Features (30 seconds)
- Common Login page with automatic backend role detection (`ADMIN` / `PATIENT`).
- Salted `scrypt` password hashing, strong password policy, 5-attempt login lockout, DB-verified cookie sessions, and strict ownership checks.
- Separate Admin Dashboard with real DB KPIs, anonymous visitor metrics, searchable Patients, filterable Assessment Records, and Altair trend charts.
- Consent-before-save history and branded `fpdf2` PDF downloads.

## 5. Technologies Used
Python 3.14 · Streamlit · SQLite (`sqlite3`) · Google Gemini (`google-genai`) · `rapidfuzz` · `fpdf2` · `altair` & `pandas` · `extra-streamlit-components` · `pytest`

## 6. Known Limitations
- Educational prototype only; **not** clinically validated, HIPAA-compliant, or a medical diagnosis tool.
- Rule-based coverage cannot detect every possible medical emergency.
- English input only; single-instance SQLite storage.
