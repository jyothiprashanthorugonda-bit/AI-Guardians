# VeritasAI

**Verify What You See. Trust What You Share.**

AI-assisted verification of an image plus its caption to surface manipulated visuals, reused old photos, and misleading context.

> **Current status:** Deliverables 1–5 implemented (auth, image upload/EXIF/offline geolocation, vision & optional reverse-image adapters, spaCy/LLM claim extraction, search/SSRF-safe evidence fetching, deterministic verdict engine & configurable scoring, background orchestrator, history, dashboard with Recharts, printable/JSON reports, settings, landing page, tests, and Docker deployment configs). See [Verification Status](#verification-notes) and [docs/deployment.md](docs/deployment.md).

---

## Repository Layout

- `/backend` — Python, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic, Argon2, pytest
- `/frontend` — React, TypeScript, Vite, Tailwind CSS v4, Framer Motion, Lucide, Recharts, Vitest
- `/docs` — Requirements, architecture, API contract, limitations

---

## Prerequisites

- **Python 3.12 or 3.13** recommended (`spaCy` v3.8.x has compatibility issues with brand-new Python 3.15 wheels; see `/docs/architecture.md`)
- **Node.js 20+ LTS** (includes `npm`)

---

## Quick Start (Clean Clone)

### 1. Backend Setup

#### Windows (PowerShell)
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
python -m spacy download en_core_web_sm
Copy-Item .env.example .env
# Edit backend/.env and set a strong JWT_SECRET (optional provider keys can stay empty for DEVELOPMENT mode)
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

#### macOS / Linux
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
python -m spacy download en_core_web_sm
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the backend health endpoint: `http://127.0.0.1:8000/api/health`

Generate a secure `JWT_SECRET`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 2. Frontend Setup

Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://localhost:8000`, keeping authentication cookies same-origin during development.

---

## Running Tests & Checks

### Backend
```bash
cd backend
pytest
```

### Frontend
```bash
cd frontend
npm run typecheck
npm test -- --run
npm run build
```

---

## Security Notes

- Secrets belong **only** in `backend/.env` (never committed). Use `backend/.env.example` as the template.
- JWTs are stored exclusively in `httpOnly`, `SameSite=Lax` cookies (`Secure` when `APP_ENV=production`). The frontend never stores tokens in `localStorage` or `sessionStorage`.
- State-changing requests validate the `Origin` header against `ALLOWED_ORIGINS`.
- Images and captions submitted for analysis (Deliverables 2+) are sent to configured third-party AI providers. Free-tier provider APIs may retain or use submitted data per their terms.
- Without provider API keys, the application operates in `DEVELOPMENT` mode and reports `INSUFFICIENT_EVIDENCE` instead of inventing results.

---

## Verification Notes

- `backend/tests/` contains pytest suites covering auth, cross-user isolation, file validation, EXIF/offline geolocation, SSRF blocking, prompt-injection isolation, source tiers, quote verification, all four deterministic verdicts, confidence scoring, history routing, dashboard stats, and fake-provider E2E execution.
- `frontend/src/test/` contains Vitest suites covering the typed API client, auth forms, routing, Verify upload/validation, Results polling/XSS/URL safety, History delete confirmation, and Dashboard empty state.
- **LIVE run note:** Testing with real `LLM_API_KEY` / `SEARCH_API_KEY` / `GOOGLE_CLOUD_VISION_API_KEY` requires configuring `backend/.env` locally (do not commit `.env`).

