![DebugForge Platform Banner](.github/assets/debugforge-banner.jpg)

# DebugForge

A report-based software debugging and system architecture training platform built with Django 5, DRF, MySQL/TiDB, React 18, TypeScript, Gemini REST, Qdrant, and S3-compatible storage.

- **Live Frontend (Vercel):** https://debugforge-eta.vercel.app
- **Live Backend Health (Render):** https://debugforge.onrender.com/api/v1/health/
- **Live Swagger API Docs:** https://debugforge.onrender.com/api/v1/docs/
- **Live Django Admin:** https://debugforge.onrender.com/admin/
- **GitHub Repository:** https://github.com/Nitinvariya28/debugforge

---

## 1. Objective and Purpose

Real production outages rarely come from toy algorithm bugs; they come from concurrency races, missing database indexes, swallowed exceptions, contract mismatches, and cross-module state leaks. DebugForge trains engineers to investigate static evidence and write production-grade incident reports without unsafe code execution on the server:

1. **Static Evidence Inspection:** Learners examine curated code snippets, SQL schemas, configs, and sanitized multi-file ZIP repositories instead of running untrusted code.
2. **Structured Incident Reporting:** Defects are documented in-browser (or uploaded as `.md`, `.txt`, `.docx`, or `.pdf` templates) with root cause, file:line citations, impact, fix, and regression prevention.
3. **Hybrid AI + Deterministic Grading:** Google Gemini witnesses extract finding matches (`0`, `0.5`, `1.0`) and rubric anchors (`0-4`), while pure Python computes weighted scores, false-positive penalties, Critical Gate caps, and XP progression.

---

## 2. Platform Metrics

| Component | Count | Details |
| :--- | :---: | :--- |
| Tracks | 25 | 15 individual tech tracks (8-12 levels) + 10 combined full-stack tracks `cs-01` to `cs-10` (15 levels) |
| Progressive Levels | 306 | Across 4 stages: Foundation (L1-5), Intermediate (L6-10), Large Project (L11-14), Master (L15) |
| Grading Rubrics | 4 | Versioned rubrics (`L1_5_V1`, `L6_10_V1`, `L11_14_V1`, `L15_V1`) |
| Large Projects | 4 | `LP-01`, `LP-03`, `LP-09`, `MASTER-01` (13 briefs, 100 ground-truth findings) |
| L1-L10 Case Bank | 30 | 6 `ACTIVE` + 24 `RESERVE` fallback cases backed by dynamic Gemini generation |
| Database Models | 31 | MySQL 8 / TiDB tables, all registered in Django Admin (`/admin/`) |
| Rule Engine Controls | 12 | Configurable grace window (120s), daily caps (5/24h), cooldowns, and weights |
| Rank Ladder | 6 Tiers | Rank E (0 XP) to Rank S (12,000+ XP), plus 5 milestone achievements |
| Vector Collections | 5 | 768-dim Qdrant Cosine collections (`debugforge_*_v1`) |
| Automated Tests | 34 | 28 Backend Pytest tests + 6 Frontend Vitest tests |

---

## 3. System Architecture and Workflow

```mermaid
flowchart LR
    SPA["React 18 + Vite (Vercel)\nHex Map, IDE, Report Deck, Charts"] -->|"HTTPS JSON + Refresh Cookie"| API["Django 5 + DRF (Render)\nAuth, Timer, Rules, Scoring"]
    API -->|"PyMySQL TLS"| DB[("TiDB Cloud / MySQL 8\n31 Tables + Audit Ledger")]
    API -->|"AWS SigV4 REST"| S3[("Supabase S3\nProject ZIPs & Uploads")]
    API -->|"Structured JSON"| LLM["Gemini REST API\nCase Gen, Hints, Judge, Embeddings"]
    API -->|"768-dim Vectors"| QDRANT[("Qdrant Cloud\nDeduplication & Similarity")]
```

### End-to-End Platform Workflow
1. **Authenticate:** Learner signs in with email and password; access JWT stays in memory while `df_refresh` rotates in an HTTP-only cookie (`SameSite=None` across Vercel and Render).
2. **Select Mission:** Browse 25 tracks (`/tracks`) and inspect unlocked levels on the Hexagonal Mission Map (`/tracks/:slug`).
3. **Start Attempt:** `POST /api/v1/attempts` checks sequential unlocks, daily caps, and cooldowns, attaches an unseen case (L1-L10) or S3 ZIP project (L11-L15), and sets an authoritative UTC `deadline_at`.
4. **Investigate and Author:** Inspect read-only evidence in the Monaco viewer, autosave drafts (`version`-locked), or download a pre-formatted `.md` template and upload `.md`/`.txt`/`.docx`/`.pdf`.
5. **Precheck and Grade:** `POST /api/v1/attempts/{id}/submit` enforces deadline + 120s grace, scans for prompt injection and Qdrant similarity (`>= 0.92`), invokes Gemini judge passes (`1` pass for L1-L10, `3` median runs for L11-L15), and calculates final score deterministically in Python.
6. **Progress and Admin Audit:** Passing unlocks `Level + 1`, records `XpLedger`, updates rank/streaks, and exposes full user, attempt, dispute, telemetry, and DB consistency controls (`reconcile_db`) in `/admin/*`.

---

## 4. Curriculum and Scoring Matrix

| Stage | Levels | Rubric | Time Limit | Max Words | Max Findings | Pass Mark | Base XP |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| Foundation | L1 - L5 | `L1_5_V1` | 30 min (1,800s) | 700 | 3 | 90.0% | 100 |
| Intermediate | L6 - L10 | `L6_10_V1` | 45 min (2,700s) | 1,500 | 8 | 90.0% | 200 |
| Large Project | L11 - L14 | `L11_14_V1` | 5 hr (18,000s) | 8,000 | 40 | 90.0% | 500 |
| Master Capstone | L15 | `L15_V1` | 10 hr (36,000s) | 12,000 | 60 | 85.0% | 1,500 |

- **Severity Multipliers:** Critical `5`, High `3`, Medium `2`, Low `1`.
- **False-Positive Penalty:** `-2.0` marks from Technical Correctness per unsupported claim.
- **Critical Gate:** Missing any Critical finding caps total score below the pass mark.

---

## 5. Core API Groups and Project Layout

| Group | Base Routes (`/api/v1/`) | Purpose |
| :--- | :--- | :--- |
| Auth and Profile | `auth/register`, `auth/login`, `auth/refresh`, `auth/logout`, `me` | JWT authentication, refresh rotation, profile and active time shield |
| Curriculum and Stats | `tracks`, `tracks/{slug}/levels`, `me/progress`, `me/xp`, `me/achievements`, `me/analytics` | 25 tracks, level progress, XP ledger, badges, 10-axis skill mastery |
| Attempt Lifecycle | `attempts`, `attempts/{id}`, `draft`, `report-upload`, `download`, `hint`, `submit`, `result` | Case/ZIP serving, autosave, template parsing, deterministic scoring |
| Staff Admin Ops | `admin/overview`, `admin/consistency/reconcile`, `admin/users`, `admin/attempts`, `admin/disputes`, `admin/integrity-flags`, `admin/cases`, `admin/projects`, `admin/tracks`, `admin/levels`, `admin/rubrics`, `admin/rule-config`, `admin/llm-logs`, `admin/audit-logs` | DB reconciliation, user management, project authoring, dispute/flag review |
| Docs and Health | `health/`, `schema/`, `docs/`, plus `/admin/` | Health check, OpenAPI 3 schema, Swagger UI, Django Admin (31 models) |

```text
project/
├── .github/assets/   # README banner graphic
├── backend/          # Django 5.2 + DRF + PyMySQL + Gemini/Qdrant/S3 + 28 pytest tests
└── frontend/         # React 18 + TypeScript + Vite 6 + Monaco + Recharts + 6 Vitest tests
```

---

## 6. Step-by-Step Installation and Initialization

### Prerequisites and Service Links
- **Runtime:** [Python 3.11+](https://www.python.org/downloads/), [Node.js 20+](https://nodejs.org/), and [MySQL 8.0+](https://dev.mysql.com/downloads/) (or [TiDB Cloud Serverless](https://tidbcloud.com/))
- **Free Cloud Keys (Optional for Live AI/Cloud Mode):**
  - **Gemini API Key:** [Google AI Studio](https://aistudio.google.com/apikey)
  - **S3 Object Storage:** [Supabase Storage](https://supabase.com/) (or keep `STORAGE_BACKEND=local`)
  - **Vector Database:** [Qdrant Cloud](https://cloud.qdrant.io/) (or leave `QDRANT_URL=` empty for offline mode)
  - **Hosting:** [Render](https://render.com/) (Backend) and [Vercel](https://vercel.com/) (Frontend)

### Step 1: Clone the Repository
```powershell
git clone https://github.com/Nitinvariya28/debugforge.git
cd debugforge
```

### Step 2: Create the Database (MySQL 8 or TiDB Cloud)
Run the following SQL once in MySQL or the [TiDB Cloud](https://tidbcloud.com/) SQL Editor:
```sql
CREATE DATABASE IF NOT EXISTS debugforge CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### Step 3: Install Backend Dependencies and Configure `backend/.env`
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```
Open `backend/.env` and set your database, Gemini, and optional cloud credentials:
```env
DJANGO_SETTINGS_MODULE=config.settings.dev
MYSQL_DATABASE=debugforge
MYSQL_USER=your-db-user
MYSQL_PASSWORD=your-db-password
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306

LLM_PROVIDER=gemini
GEMINI_API_KEY=your-google-ai-studio-key

# Use "local" for disk storage OR "s3" for Supabase S3 / Cloudflare R2
STORAGE_BACKEND=local
# Optional Qdrant Cloud REST endpoint
QDRANT_URL=
QDRANT_API_KEY=
```

### Step 4: Initialize Database, Seed Curriculum, and Start Backend
```powershell
.\venv\Scripts\python.exe backend\manage.py migrate
.\venv\Scripts\python.exe backend\manage.py seed_curriculum
.\venv\Scripts\python.exe backend\manage.py import_content_bank
.\venv\Scripts\python.exe backend\manage.py seed_reserve_cases
.\venv\Scripts\python.exe backend\manage.py seed_demo_data
.\venv\Scripts\python.exe backend\manage.py reconcile_db

# Optional: sync embeddings to Qdrant Cloud (if QDRANT_URL is set)
.\venv\Scripts\python.exe backend\manage.py sync_vector_outbox --batch-size 100

# Start Django server (API: http://127.0.0.1:8000/api/v1/ | Swagger: /api/v1/docs/ | Admin: /admin/)
.\venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
```

### Step 5: Install Frontend Dependencies and Start Vite
```powershell
Copy-Item frontend\.env.example frontend\.env
Set-Location .\frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser.

### Step 6: Seeded Demo Accounts (Password: `DebugForge!Demo2026`)
- **Admin:** `admin@debugforge.dev`
- **Reviewer:** `reviewer@debugforge.dev`
- **Learners:** `aarav.patel@example.com`, `maya.chen@example.com`

### Step 7: Verification and Cloud Deployment Summary
```powershell
# Backend checks, OpenAPI validation, DB consistency audit, and 28 pytest tests
.\venv\Scripts\python.exe backend\manage.py check
.\venv\Scripts\python.exe backend\manage.py spectacular --validate --fail-on-warn
.\venv\Scripts\python.exe backend\manage.py reconcile_db --check-only
Set-Location .\backend; ..\venv\Scripts\pytest.exe

# Frontend production build and 6 Vitest tests
Set-Location .\frontend; npm run build; npm test
```
- **Render (Backend):** Set Root Directory to `backend`, Build Command `pip install -r requirements.txt && python manage.py collectstatic --noinput`, Start Command `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`, and `DJANGO_SETTINGS_MODULE=config.settings.prod`.
- **Vercel (Frontend):** Set Root Directory to `frontend`, Build Command `npm run build`, Output Directory `dist`, and `VITE_API_BASE_URL=https://<your-render-domain>/api/v1` (`CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` on Render must match the Vercel URL).
