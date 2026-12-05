# DebugForge (Debugging Assistant)

A report-based software debugging and system architecture mastery platform across 15 progressive levels and 25 tracks.

## Project Structure

```text
project/
├── backend/        # Python, Django 5, DRF, MySQL 8/TiDB, Gemini REST, Qdrant REST, Local/S3 storage
└── frontend/       # React, TypeScript, Vite (ready for frontend build)
```

## Backend Setup & Verification (100% Free-Tier Stack)

1. Activate `venv` and copy `backend/.env.example` to `backend/.env` (fill MySQL credentials and free Google AI Studio `GEMINI_API_KEY`).
2. Run database migrations & seeders:
   ```powershell
   .\venv\Scripts\python.exe backend\manage.py migrate
   .\venv\Scripts\python.exe backend\manage.py seed_curriculum
   .\venv\Scripts\python.exe backend\manage.py import_content_bank
   .\venv\Scripts\python.exe backend\manage.py seed_reserve_cases
   .\venv\Scripts\python.exe backend\manage.py seed_demo_data
   ```
3. Run system, schema, and test checks:
   ```powershell
   .\venv\Scripts\python.exe backend\manage.py check
   .\venv\Scripts\python.exe backend\manage.py spectacular --validate --fail-on-warn
   .\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests -v
   ```
4. Documentation index: see [../documnetation/README.md](../documnetation/README.md).
