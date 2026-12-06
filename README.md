<div align="center">

![DebugForge Platform Banner](.github/assets/debugforge-banner.jpg)

# DebugForge — Report-Based Software Debugging & Architecture Mastery Arena

**An interactive, AI-witnessed & deterministically graded software debugging platform across 25 technology tracks, 306 progressive levels, multi-file repositories, and full-stack telemetry.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React](https://img.shields.io/badge/React-18.3-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0%20%2F%20TiDB-4479A1?style=for-the-badge&logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Gemini](https://img.shields.io/badge/Google%20Gemini-REST%20API-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Qdrant](https://img.shields.io/badge/Qdrant-768d%20Vector%20DB-DC244C?style=for-the-badge)](https://qdrant.tech/)
[![Supabase S3](https://img.shields.io/badge/Supabase-S3%20Storage-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)

</div>

---

## Table of Contents

1. [Objective & Purpose](#-1-objective--purpose)
2. [Platform at a Glance (Key Numbers)](#-2-platform-at-a-glance-key-numbers)
3. [System Architecture & Visual Topology](#-3-system-architecture--visual-topology)
4. [Curriculum, Rubrics & Gamification Numerics](#-4-curriculum-rubrics--gamification-numerics)
5. [Step-by-Step End-to-End Workflow](#-5-step-by-step-end-to-end-workflow)
6. [Complete REST API & Admin Reference](#-6-complete-rest-api--admin-reference)
7. [Repository Structure](#-7-repository-structure)
8. [Step-by-Step Setup Guide (Local & Cloud Free Tier)](#-8-step-by-step-setup-guide-local--cloud-free-tier)
9. [Demo Accounts & Verification Commands](#-9-demo-accounts--verification-commands)
10. [Production Deployment Checklist](#-10-production-deployment-checklist)

---

## 🎯 1. Objective & Purpose

### Why DebugForge Exists
Traditional coding platforms evaluate small algorithm snippets by running unit tests against toy single-file patches. Real software engineering failures rarely look like LeetCode puzzles—they stem from **concurrency races, broken SQL indexes, leaky exception handlers, contract drift, misconfigured auth/CORS policies, and cross-module state bugs**.

**DebugForge solves this by shifting from code-patching to static-evidence incident investigation:**
1. **Zero Server-Side Code Execution Risk:** Learners never execute arbitrary untrusted code on the backend; every challenge uses curated static source files, SQL schemas, configs, logs, and sanitized multi-file ZIP archives.
2. **Real Engineering Communication:** Instead of guessing a one-line tweak, learners diagnose root causes, cite exact `file:line` evidence, quantify impact, propose fixes, and define regression guards via an interactive **Defect Report Deck** or downloadable/uploadable Markdown/DOCX/PDF templates.
3. **Unbiased Hybrid Grading:** Structured LLM witnesses (`Google Gemini REST` with schema auto-repair) extract semantic evidence matches and rubric anchors (`0–4`), while **pure deterministic Python** computes all final marks, severity weighting, false-positive deductions, and Critical Gate caps.
4. **Enterprise Data Integrity:** Server-authoritative UTC timers, rotating HTTP-only JWT refresh cookies, prompt-injection & plagiarism scanners, and an atomic 8-step DB consistency engine keep learner XP, progression locks, and audit trails strictly consistent.

---

## 📊 2. Platform at a Glance (Key Numbers)

| Dimension | Metric | Exact Details |
| :--- | :---: | :--- |
| **Learning Tracks** | **25** | **15** Individual (Languages, Databases, Frontend, Frameworks) + **10** Combined Full-Stack (`cs-01` – `cs-10`) |
| **Progressive Levels** | **306** | Spanning **Levels 1–15** across 4 difficulty stages (`FOUNDATION`, `INTERMEDIATE`, `LARGE_PROJECT`, `MASTER`) |
| **Grading Rubrics** | **4** | Versioned rubrics (`L1_5_V1`, `L6_10_V1`, `L11_14_V1`, `L15_V1`) with `85.0%`–`90.0%` pass thresholds |
| **Rule Engine Knobs** | **12** | Live `RuleConfig` controls (grace window, daily caps, cooldowns, Critical Gate, severity multipliers) |
| **Large/Master Projects** | **4** | `LP-01`, `LP-03`, `LP-09`, `MASTER-01` totaling **13** level briefs & **100** ground-truth findings |
| **L1–L10 Case Bank** | **30** | **6** `ACTIVE` + **24** `RESERVE` fallback cases backed by dynamic Gemini generation + validation |
| **Database Models** | **31** | Normalized MySQL 8 / TiDB tables, all registered in Django Admin (`/admin/`) |
| **Defect Radar Axes** | **10** | Live mastery scoring across `logic_edge_cases`, `security_privacy`, `performance_scale`, etc. |
| **Gamification System** | **6 Tiers / 5 Badges** | Rank ladder **E (`0 XP`) → S (`12,000+ XP`)**, streaks, first-try bonuses, and milestone achievements |
| **Qdrant Vector Collections** | **5** | `768`-dim Cosine collections (`case_questions`, `case_solutions`, `reference_findings`, `user_reports`, `project_chunks`) |
| **Automated Test Coverage** | **34 Tests** | **28** Backend `pytest` integration/unit tests + **6** Frontend `Vitest` unit/UI tests |

---

## 🏗 3. System Architecture & Visual Topology

### Full-Stack Component Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend SPA (React 18 + Vite 6 + TypeScript)"]
        UI["Interactive Gaming HUD & Dual Light/Dark Theme"]
        HEX["Hexagonal Skill Map & Mission Select"]
        IDE["Attempt IDE (Monaco Viewer + TimerBar + ReportForm)"]
        CHARTS["Visual Analytics (Recharts Radar, Bar, Area & SVG Rings)"]
        ADMIN_UI["Staff Admin Console (8 Tabs + 1-Click DB Reconcile)"]
    end

    subgraph API["Backend Engine (Django 5.2 + DRF + SimpleJWT)"]
        AUTH["Auth & Rotating HttpOnly df_refresh Cookie (Argon2)"]
        RULES["Rules Engine & Lazy Timer (enforce_if_expired)"]
        ACQ["Case Acquisition (ACTIVE -> 2x LLM Loop -> RESERVE / ZIP Bank)"]
        GW["Provider-Agnostic LLM Gateway (Gemini / HF + JSON Repair)"]
        EVAL["Evaluation Pipeline (Prechecks + Witness Runs + score_report)"]
        CONSISTENCY["DB Consistency Audit & Atomic Repair (reconcile_db)"]
        DJ_ADMIN["Django Admin (/admin/ — 31 Registered Models)"]
    end

    subgraph Cloud["Persistence & Free-Tier Cloud Services"]
        MYSQL[("MySQL 8 / TiDB\n(utf8mb4, STRICT_TRANS_TABLES)")]
        S3[("Supabase S3 / Cloudflare R2 / Local Disk\n(Zero-Dep AWS SigV4 REST)")]
        GEMINI["Google Gemini REST API\n(gemini-3.5-flash / flash-lite / embedding-001)"]
        QDRANT[("Qdrant Cloud Vector Store\n(768-dim Cosine via VectorOutbox)")]
    end

    Client -->|"REST JSON + Bearer JWT + Cookie"| API
    AUTH --> MYSQL
    RULES --> MYSQL
    ACQ --> GW
    ACQ --> S3
    GW --> GEMINI
    EVAL --> GW
    EVAL --> MYSQL
    EVAL --> QDRANT
    CONSISTENCY --> MYSQL
    DJ_ADMIN --> MYSQL
```

### Technology Stack Summary

| Layer | Technologies Used | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18.3, TypeScript 5.7, Vite 6.0, TailwindCSS 3.4, Zustand 5, React Hook Form + Zod, Monaco Editor, Recharts 2.15, Framer Motion | Interactive gaming dashboard, Hex Mission Select, split-pane code/report IDE, live charts, Admin Ops UI |
| **Backend** | Python 3.11+, Django 5.2, Django REST Framework 3.18, SimpleJWT, `drf-spectacular` (OpenAPI 3), Pydantic v2, Argon2, PyMySQL | REST API, rules engine, authoritative timer, judge pipeline, pure-Python scoring, ZIP/upload parsers |
| **Database** | MySQL 8.0 / TiDB Cloud (`utf8mb4`, `STRICT_TRANS_TABLES`) | Authoritative relational ledger, progression, submissions, evaluations, and audit logs |
| **AI & Embeddings** | Google Gemini Developer REST (`gemini-3.5-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-001`) + optional Hugging Face Router | L1–L10 case generation/validation, hints, untrusted report judging, 768-dim embeddings |
| **Vector Store** | Qdrant Cloud / Local REST (`768`-dim Cosine, UUIDv5 deterministic IDs) | Semantic case deduplication (`0.85`/`0.92`) & cross-submission plagiarism detection (`0.92`) |
| **Object Storage** | Stdlib AWS SigV4 REST client (`Supabase S3` / `Cloudflare R2` / `MinIO`) or Local `./storage` | Sanitized L11–L15 repository ZIP bundles & learner uploaded report files |

---

## 📈 4. Curriculum, Rubrics & Gamification Numerics

### 25-Track Curriculum Distribution

```mermaid
pie title 25 Curriculum Tracks Across Domains
    "Combined Full-Stack (15L)" : 10
    "Backend Frameworks (12L)" : 5
    "Databases (10L)" : 4
    "Core Languages (10L)" : 3
    "Frontend Core (8-10L)" : 3
```

| Track Family | Count | Track Slugs | Levels per Track |
| :--- | :---: | :--- | :---: |
| **Languages** | 3 | `python`, `cpp`, `java` | `10` |
| **Databases** | 4 | `sql`, `mysql`, `postgresql`, `mongodb` | `10` |
| **Frontend** | 3 | `html` (`8L`), `css` (`8L`), `javascript` (`10L`) | `8 – 10` |
| **Frameworks** | 5 | `react`, `nodejs`, `express`, `django`, `drf` | `12` |
| **Combined Stacks** | 10 | `cs-01` through `cs-10` (e.g., `Python+DRF+MySQL`, `React+DRF+PostgreSQL`, `MERN`) | `15` |

### Grading Rubrics & Stage Constraints

| Stage | Levels | Rubric | Time Limit | Max Words | Max Finding Blocks | Pass Mark | Base XP | Judge Runs |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Foundation** | L1–L5 | `L1_5_V1` | `1,800s` (30m) | `700` | `3` | `90.0%` | `100 XP` | `1` pass |
| **Intermediate** | L6–L10 | `L6_10_V1` | `2,700s` (45m) | `1,500` | `8` | `90.0%` | `200 XP` | `1` pass |
| **Large Project** | L11–L14 | `L11_14_V1` | `18,000s` (5h) | `8,000` | `40` | `90.0%` | `500 XP` | `3` median |
| **Master Capstone** | L15 | `L15_V1` | `36,000s` (10h) | `12,000` | `60` | `85.0%` | `1,500 XP` | `3` median |

### Rubric Weight Matrix (100 Marks Total)

| Criterion | `L1_5_V1` & `L6_10_V1` | `L11_14_V1` | `L15_V1` (Master) |
| :--- | :---: | :---: | :---: |
| **Coverage (Severity-Weighted Findings)** | `25` | `35` | `30` |
| **Evidence & Root Cause** | `20` | `20` | `20` |
| **Technical Correctness** *(−2.0 per false positive)* | `20` | `10` | `10` |
| **Impact & Risk** | `15` | `15` | `10` |
| **Correction / Fix** | `15` | `15` | `15` |
| **Prevention & Clarity** | `5` | `5` | `5` |
| **Cross-Module Interaction Chains** | `—` | `—` | `10` |

### Player Rank Ladder & Rate/Cooldown Rules

| Rank | Tier | XP Range | Level Formula | Active Rules (`RuleConfig`) | Value |
| :---: | :--- | :---: | :---: | :--- | :---: |
| **E** | `RECRUIT` | `0 – 499` | $\lfloor \text{XP} / 250 \rfloor + 1$ | **Post-Deadline Grace Window** | `120s` |
| **D** | `TRIAGER` | `500 – 1,499` | 3 Divisions / Tier | **L1–L10 Daily Attempt Cap** | `5 / 24h` |
| **C** | `BUG HUNTER` | `1,500 – 3,499` | **Achievements (`5`)** | **L11–L14 Fail Cooldown** | `24 hours` |
| **B** | `SENTINEL` | `3,500 – 6,999` | `+50` to `+500 XP` | **L15 Fail Cooldown / 90d Limit** | `7 days` / `3 attempts` |
| **A** | `ARCHITECT` | `7,000 – 11,999` | **Severity Multipliers** | **Critical / High / Med / Low** | `5` / `3` / `2` / `1` |
| **S** | `GRANDMASTER` | `12,000 – 25,000+` | **API Throttles** | Login `5/m` · Start `10/m` · Draft `4/m` · ZIP `5/hr` | Enforced |

---

## 🔄 5. Step-by-Step End-to-End Workflow

### 5.1 Attempt Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> PREPARING: POST /api/v1/attempts
    PREPARING --> ACTIVE: Case/Project attached + deadline_at computed
    ACTIVE --> SUBMITTED: POST /submit (MANUAL or within 120s GRACE)
    ACTIVE --> SUBMITTED: Server clock > deadline_at + 120s (TIMEOUT lock)
    SUBMITTED --> EVALUATING: Judge pipeline acquires submission
    EVALUATING --> EVALUATED: Scoring + XpLedger + LevelProgress persisted
    EVALUATING --> EVAL_ERROR: Provider timeout (draft & timer preserved)
    ACTIVE --> VOIDED: Admin /void action
    SUBMITTED --> VOIDED: Admin /void action
    EVAL_ERROR --> VOIDED: Admin /void action
```

### 5.2 Detailed Runtime Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Learner as Learner (React SPA)
    participant API as Django DRF API
    participant Rules as Rules & Timer Engine
    participant LLM as Gemini REST / Reserve Pool
    participant Judge as Prechecks & Pure-Python Scorer
    participant Store as MySQL 8 + Supabase S3 + Qdrant

    Learner->>API: POST /api/v1/auth/login (email, password)
    API-->>Learner: 200 Bearer Access JWT (memory) + HttpOnly df_refresh cookie
    Learner->>API: GET /api/v1/tracks/{slug}/levels
    API-->>Learner: Hex Map & Card progression states (PASSED/AVAILABLE/LOCKED)

    Learner->>API: POST /api/v1/attempts {track, level_number}
    API->>Rules: Verify sequential unlock, active_lock_key, cooldowns & caps
    alt Levels 1-10 (LLM_CASE)
        API->>LLM: acquire_case_for_attempt (ACTIVE -> 2x Gen/Validate -> RESERVE)
    else Levels 11-15 (PROJECT_BANK / MASTER)
        API->>Store: pick_unseen_project -> ProjectBrief + S3 ZIP manifest
    end
    API-->>Learner: 201 Attempt UUID + Evidence + Authoritative deadline_at

    loop Investigation Phase
        Learner->>API: PUT /api/v1/attempts/{id}/draft (optimistic version lock)
        opt Optional Offline Authoring
            Learner->>Learner: Download pre-formatted .md template
            Learner->>API: POST /api/v1/attempts/{id}/report-upload (.md/.txt/.docx/.pdf <= 5MB)
        end
        opt Optional L11-L15 ZIP Download
            Learner->>API: GET /api/v1/attempts/{id}/download (watermarked ZIP via S3)
        end
    end

    Learner->>API: POST /api/v1/attempts/{id}/submit
    API->>Judge: run_prechecks (word count, empty sections, path check, injection regex)
    API->>Store: Check Qdrant similarity (>= 0.92 plagiarism flag)
    Judge->>LLM: 1 run (L1-10) or 3 median runs (L11-15) inside <untrusted_learner_report>
    Judge->>Judge: score_report() (Coverage + Rubric Anchors - 2.0*FP + Critical Gate)
    Judge->>Store: Persist Evaluation, FindingMatches, XpLedger, LevelUnlock, VectorOutbox
    API-->>Learner: 200 Score Ring, Rubric Radar, Findings & Unlocked Solution (if passed)
```

### 5.3 Deterministic Scoring Pipeline Flowchart

```mermaid
flowchart LR
    SUB["Learner Submission\n(content_json)"] --> PRE["Deterministic Prechecks\n(Word Count, Paths, Injection Scan)"]
    PRE --> QCHK["Qdrant Similarity\n(Threshold >= 0.92)"]
    QCHK --> WIT["Gemini Witness Judge\n(Returns Credits 0/0.5/1 + Anchors 0-4)"]
    WIT --> COV["Coverage Marks\nsum(SevWeight * Credit) / sum(SevWeight)"]
    WIT --> ANC["Rubric Anchor Marks\n{4:100%, 3:90%, 2:70%, 1:40%, 0:0%}"]
    COV --> PEN["False-Positive Penalty\n(-2.0 marks per FP)"]
    ANC --> PEN
    PEN --> GATE{"Critical Gate:\nAny Critical Finding < 0.5?"}
    GATE -- "Yes" --> CAP["Cap Score < Pass Mark\n(gate_applied = true)"]
    GATE -- "No" --> FINAL["Final Evaluation Score\n(Update XP, Rank, Streak, Unlock L+1)"]
    CAP --> FINAL
```

### 5.4 Step-by-Step User & Admin Journey
1. **Authenticate:** Learner registers or signs in; access JWT stays in memory while `df_refresh` rotates in an HTTP-only cookie (`apiClient.ts` uses a single-flight `401` lock for parallel requests).
2. **Inspect Dashboard HUD:** View Rank Tier (`E`–`S`), Division pips, Track Collection mini gauges, 10-axis Combat Skill Radar (`RADAR | BARS`), and weak-skill quests.
3. **Select Mission on Hex Map:** Open any of the 25 tracks (`/tracks/:slug`), inspect Act I/II/III progress telemetry, and launch an attempt.
4. **Investigate Static Evidence:** Inspect syntax-highlighted files in the Monaco viewer (or download the watermarked ZIP for L11–L15 projects) against the server-synced countdown clock (`TimerBar`).
5. **Author or Upload Report:** Fill the structured Defect Report Deck (`case_summary`, `findings[]`, `finding_chains[]` for L15) or download the pre-formatted `.md` template and upload `.md`/`.txt`/`.docx`/`.pdf` (concise ~60–150 word accurate diagnostics receive full marks).
6. **Submit & Debrief:** Receive instant deterministic scoring, circular verdict gauge, Rubric Radar/Bars breakdown, and unlocked reference solution upon passing (`>= 90%` L1–L14, `>= 85%` L15).
7. **Appeal or Practice:** File a score dispute (`/evaluations/{id}/dispute`) if needed or inspect `ActivityPage` cumulative XP velocity and `AnalyticsPage` radial mastery gauges.
8. **Admin Operations & DB Consistency:** Staff inspect users, void stalled attempts, resolve disputes/flags, manage projects/rules in `/admin/*` or Django `/admin/`, and run 1-click atomic consistency reconciliation (`manage.py reconcile_db`).

---

## 🔌 6. Complete REST API & Admin Reference

Interactive Swagger UI is served at **`/api/v1/docs/`** (OpenAPI 3.0.3 schema at **`/api/v1/schema/`**; health check at **`/api/v1/health/`**).

<details>
<summary><strong>Click to expand all /api/v1/ Endpoint Groups & 31 Registered Django Admin Models</strong></summary>

### Auth, Profile & Analytics
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register`, `login`, `refresh`, `logout` | Argon2 registration, throttled login (`5/min`), rotating refresh cookie, blacklist logout |
| `GET`/`PATCH` | `/api/v1/me` | Profile, `total_xp`, streaks, preferred track, active time accommodation multiplier |
| `GET` | `/api/v1/tracks`, `/tracks/{slug}`, `/tracks/{slug}/levels` | 25 tracks & level lock/best-score progression states |
| `GET` | `/api/v1/me/progress`, `/me/xp`, `/me/achievements`, `/me/analytics` | Active mission, `XpLedger`, badges, and 10-category mastery scores |

### Attempt Lifecycle & Grading
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/attempts` | Start level (`10/min`); runs rules engine, binds case/project, sets `deadline_at` |
| `GET` | `/api/v1/attempts/{id}` | Lazy timeout check (`enforce_if_expired`), evidence files/manifest, draft & limits |
| `PUT` | `/api/v1/attempts/{id}/draft` | Optimistic-versioned autosave (`4/min`, returns `409` on stale version) |
| `POST` | `/api/v1/attempts/{id}/report-upload` | Parse `.md`, `.txt`, `.docx`, or `.pdf` (`<= 5 MB`) into `content_json` |
| `GET` | `/api/v1/attempts/{id}/download` | Stream watermarked L11–L15 ZIP archive from S3/local (`5/hr`, logs `DownloadEvent`) |
| `POST` | `/api/v1/attempts/{id}/hint` | Request directional hint (`HintOutput`) without spoiling `file:line` solutions |
| `POST` | `/api/v1/attempts/{id}/submit` | Enforces deadline + 120s grace, executes prechecks + Gemini witness + `score_report` |
| `GET` | `/api/v1/attempts/{id}/result` | Score, criteria marks, matched/missed findings, critical gate, gated reference reveal |
| `POST` | `/api/v1/evaluations/{id}/dispute` | Raise 1:1 learner score dispute for reviewer triage |

### Staff / Admin Operations (`/api/v1/admin/*` + Django `/admin/`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/admin/overview` | Live 15-metric platform counts + `audit_database_issues()` consistency report |
| `POST` | `/api/v1/admin/consistency/reconcile` | Atomic repair of profiles, XP ledger drift, stale locks, expired attempts, & track counts |
| `GET`/`PATCH` | `/api/v1/admin/users`, `.../{id}`, `.../{id}/accommodation` | User directory, role/active toggles (blocks self-demotion), Time Shield grants |
| `GET`/`POST` | `/api/v1/admin/attempts`, `.../{id}/void` | Attempt telemetry monitor & lock-safe void action |
| `GET`/`POST` | `/api/v1/admin/disputes`, `.../resolve`, `/integrity-flags`, `.../review` | Dispute overrides & prompt-injection/similarity/download-anomaly review |
| `GET`/`POST`/CRUD | `/api/v1/admin/cases`, `/projects` (+ `/upload-zip`, `/findings`, `/publish`), `/tracks`, `/levels`, `/rubrics`, `/rule-config` | Full content bank, ZIP-Slip/secret validator, curriculum & rules management |
| `GET` | `/api/v1/admin/llm-logs`, `/audit-logs` | LLM token/latency/error telemetry & immutable administrative audit trail |

**31 Django Admin Models (`/admin/`):**
- `accounts`: `User`, `Profile`, `TimeAccommodation` (`3`)
- `catalog`: `Track` (`1`)
- `curriculum`: `Rubric`, `Level`, `RuleConfig` (`3`)
- `progression`: `LevelProgress`, `XpLedger` (`2`)
- `gamification`: `Achievement`, `UserAchievement` (`2`)
- `llmcases`: `LlmCase`, `ServedCase` (`2`)
- `projectbank`: `LargeProject`, `ProjectBrief`, `ReferenceFinding`, `ProjectAssignment` (`4`)
- `attempts`: `Attempt`, `ReportDraft`, `Submission`, `HintUsage`, `DownloadEvent` (`5`)
- `evaluation`: `Evaluation`, `EvaluationRun`, `FindingMatch` (`3`)
- `adminops`: `Dispute`, `IntegrityFlag`, `PromptTemplate`, `LlmCallLog`, `VectorOutbox`, `AuditLog` (`6`)

</details>

---

## 📁 7. Repository Structure

```text
project/
├── .github/assets/                 # README visual assets (debugforge-banner.jpg)
├── backend/                        # Django 5.2 + DRF + SimpleJWT + PyMySQL API server
│   ├── apps/
│   │   ├── accounts/               # Email auth, Argon2, Profile, TimeAccommodation
│   │   ├── adminops/               # Consistency audit/reconcile, Disputes, Flags, Logs, Admin REST APIs
│   │   ├── analytics/              # 10-category mastery radar & remediation advice
│   │   ├── attempts/               # Attempt lifecycle, lazy UTC timer, drafts, .md/.docx/.pdf parser
│   │   ├── catalog/                # 25 Tracks & metadata
│   │   ├── common/                 # Exceptions, pagination, permissions, Local/S3 SigV4 storage, throttles
│   │   ├── curriculum/             # Levels, Rubrics, RuleConfig, curriculum seeders
│   │   ├── evaluation/             # Prechecks, injection scan, Gemini witness pipeline, score_report
│   │   ├── gamification/           # Achievements & milestone evaluation
│   │   ├── llm/                    # Gemini & Hugging Face REST gateway + Pydantic JSON repair
│   │   ├── llmcases/               # Active/Reserve L1-L10 cases, ServedCase tracking, case generator
│   │   ├── progression/            # LevelProgress state machine, XpLedger, cooldowns/caps engine
│   │   ├── projectbank/            # L11-L15 LargeProjects, ZIP validator & watermark builder
│   │   └── vectorstore/            # Qdrant REST HTTP client & transactional VectorOutbox
│   ├── config/                     # Settings (base/dev/prod), PyMySQL shim, root URLs
│   ├── prompts/                    # Versioned prompts (generator, validator, judge, hint_writer, repair_json)
│   ├── tests/                      # 28 Pytest unit & API security/lifecycle tests
│   ├── .env.example                # Backend environment template
│   └── requirements.txt
└── frontend/                       # React 18 + TypeScript + Vite 6 SPA
    ├── src/
    │   ├── app/                    # AppRouter (route guards) & AppShell HUD
    │   ├── components/ui/          # BrandMark, Button, Card, Badge, Input, Modal, Toast
    │   ├── features/               # Landing, Auth, Dashboard, Tracks, Attempts, Results, Analytics, Profile, Admin
    │   ├── lib/                    # apiClient (single-flight 401 refresh), schemas, rankSystem, timerSync, themeStore
    │   ├── styles/                 # Dual dark/light CSS tokens & globals
    │   └── test/                   # 6 Vitest + React Testing Library specs
    ├── .env.example                # Frontend environment template
    └── package.json
```

---

## 🛠 8. Step-by-Step Setup Guide (Local & Cloud Free Tier)

### Step 1: Prerequisites
- **Python 3.11+** (verified on `3.14.0`)
- **Node.js 20+** and `npm`
- **MySQL 8.0+** (local `127.0.0.1:3306` or **TiDB Cloud Serverless** Free Tier)
- **Free Cloud Keys:**
  - **Google AI Studio (`GEMINI_API_KEY`)** — free tier for LLM case generation, witness judging, and `768`-dim embeddings
  - **Supabase Storage (`STORAGE_BACKEND=s3`)** *(optional, 1 GB free without credit card)* or **Cloudflare R2** *(10 GB free)* — or keep `STORAGE_BACKEND=local`
  - **Qdrant Cloud (`QDRANT_URL` + `QDRANT_API_KEY`)** *(optional, 1 GB RAM / 4 GB Disk free cluster)*

### Step 2: Create Database & Configure Python Environment

Create the MySQL database:
```sql
CREATE DATABASE debugforge CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'debugforge'@'localhost' IDENTIFIED BY 'your-strong-password';
GRANT ALL PRIVILEGES ON debugforge.* TO 'debugforge'@'localhost';
FLUSH PRIVILEGES;
```

Create and populate `venv` and `backend/.env`:
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend/.env` with your MySQL credentials, `GEMINI_API_KEY`, and optional Supabase S3 + Qdrant Cloud settings:
```env
# Database (MySQL 8 / TiDB)
MYSQL_DATABASE=debugforge
MYSQL_USER=debugforge
MYSQL_PASSWORD=your-strong-password
MYSQL_HOST=localhost
MYSQL_PORT=3306

# Gemini REST API (Free Tier)
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-google-ai-studio-key
GEMINI_GENERATOR_MODEL=gemini-3.5-flash-lite
GEMINI_HINT_MODEL=gemini-3.5-flash-lite
GEMINI_VALIDATOR_MODEL=gemini-3.5-flash-lite
GEMINI_JUDGE_MODEL=gemini-3.5-flash
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSION=768
LLM_TIMEOUT_SECONDS=45

# Storage: use "local" for disk OR "s3" for Supabase S3 / Cloudflare R2
STORAGE_BACKEND=s3
S3_ENDPOINT_URL=https://YOUR_PROJECT_REF.storage.supabase.co/storage/v1/s3
S3_ACCESS_KEY_ID=your-s3-access-key-id
S3_SECRET_ACCESS_KEY=your-s3-secret-access-key
S3_BUCKET_NAME=debugforge-assets
S3_REGION=ap-south-1

# Qdrant Cloud (optional; leave blank for offline mode)
QDRANT_URL=https://YOUR-CLUSTER-ID.cloud.qdrant.io
QDRANT_API_KEY=your-qdrant-api-key
QDRANT_COLLECTION_PREFIX=debugforge
QDRANT_TIMEOUT_SECONDS=15
```

### Step 3: Run Migrations, Seeders & Sync Cloud Storage / Vectors

```powershell
.\venv\Scripts\python.exe backend\manage.py migrate
.\venv\Scripts\python.exe backend\manage.py seed_curriculum
.\venv\Scripts\python.exe backend\manage.py import_content_bank
.\venv\Scripts\python.exe backend\manage.py seed_reserve_cases
.\venv\Scripts\python.exe backend\manage.py seed_demo_data
.\venv\Scripts\python.exe backend\manage.py reconcile_db

# Optional: index embeddings into Qdrant Cloud (in batches of 100)
.\venv\Scripts\python.exe backend\manage.py sync_vector_outbox --batch-size 100
```

Start the Django API server (API at `/api/v1/`, Swagger at `/api/v1/docs/`, Admin at `/admin/`):
```powershell
.\venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
```

### Step 4: Configure & Start Frontend

```powershell
Copy-Item frontend\.env.example frontend\.env
Set-Location .\frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** in your browser.

---

## 🧪 9. Demo Accounts & Verification Commands

### Seeded Demo Credentials (Password: `DebugForge!Demo2026`)

| Role | Email | Access Scope |
| :--- | :--- | :--- |
| **Admin** | `admin@debugforge.dev` | Full access to React `/admin/*` Console, Django `/admin/`, and `reconcile_db` |
| **Reviewer** | `reviewer@debugforge.dev` | Dispute appeals, Integrity Flag review, and LLM Case promotion |
| **Learner** | `aarav.patel@example.com` | Pre-seeded learner profile (`cs-09` stack, sample XP & attempts) |
| **Learner** | `maya.chen@example.com` | Pre-seeded senior learner profile (`cs-09` stack, higher XP & streak) |

### Full Verification Suite

```powershell
# 1. Django system check, OpenAPI schema validation, and DB consistency audit
.\venv\Scripts\python.exe backend\manage.py check
.\venv\Scripts\python.exe backend\manage.py spectacular --validate --fail-on-warn
.\venv\Scripts\python.exe backend\manage.py reconcile_db --check-only

# 2. Backend test suite (28 unit + API lifecycle & security tests)
Set-Location .\backend; ..\venv\Scripts\pytest.exe

# 3. Frontend TypeScript check, Vite production bundle, and Vitest suite (6 tests)
Set-Location .\frontend; npm run build; npm test
```

---

## 🚀 10. Production Deployment Checklist

1. **Database:** Provision **TiDB Cloud Serverless** (Free Tier) or managed **MySQL 8**, set `MYSQL_*` + `DB_SSL_CA`, and run `migrate`, seeders, and `reconcile_db`.
2. **Backend Host (Render / Railway / Fly.io / VPS):**
   - Set `DJANGO_SETTINGS_MODULE=config.settings.prod` (`prod.py` enforces `DEBUG=False`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, and fails closed if `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, or `DB_PASSWORD` are missing/default).
   - Set `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` to your deployed frontend domain (`https://...`).
   - Run `python backend/manage.py collectstatic --noinput` (`154` static files verified).
3. **Cloud Storage & Vector DB:** Set `STORAGE_BACKEND=s3` (Supabase Storage / Cloudflare R2), run `import_content_bank`, and flush vectors with `sync_vector_outbox`.
4. **Frontend Host (Vercel / Cloudflare Pages / Netlify):** Set `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1` and deploy `frontend/` (`npm run build` → `dist/`).
