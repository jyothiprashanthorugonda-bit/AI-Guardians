# VeritasAI — Architecture & Technology Choices

## 1. System Overview

VeritasAI is split into a FastAPI backend (`/backend`) and a React + TypeScript + Vite frontend (`/frontend`). In development, Vite proxies `/api` requests to `http://localhost:8000` so cookies remain same-origin.

```mermaid
flowchart LR
    UI["React + Vite Frontend\n(:5173, proxies /api)"] --> API["FastAPI Backend\n(:8000)"]
    API --> AUTH["Auth / Security\n(Argon2 + httpOnly JWT)"]
    API --> ORCH["Pipeline Orchestrator\n(Background Jobs)"]
    ORCH --> MODS["Domain Modules\nuploads, image_processing,\nexif, claims, evidence,\nverification, reports"]
    ORCH --> PROV["Provider Adapters\nLLM | Vision | Search | Reverse Image"]
    API --> DB["SQLAlchemy 2.0\nSQLite (local) / PostgreSQL"]
```

## 2. Technology Choices

| Layer | Technology | Rationale |
|-------|------------|-----------|
| Backend runtime | Python 3.12 / 3.13 (recommended) | Full wheel availability for `spaCy` v3.8.x and C-extension dependencies. Python 3.15 is newly released and may require source compilation for NLP wheels. |
| API framework | FastAPI + Uvicorn | Async support, OpenAPI generation, strong Pydantic v2 integration. |
| Validation / Config | Pydantic v2 + `pydantic-settings` | Strict typed request/response contracts and environment-based configuration. |
| ORM / Migrations | SQLAlchemy 2.0 + Alembic | Portable `Mapped` models across SQLite and PostgreSQL with explicit schema migrations. |
| Password hashing | Argon2id (`argon2-cffi`) | Memory-hard password hashing resistant to brute force. |
| Auth tokens | PyJWT in `httpOnly`, `SameSite=Lax` cookie | Zero client-side token storage; paired with `Origin` CSRF validation and per-user `token_version` revocation. |
| Frontend | React + TypeScript + Vite | Fast HMR, strict typing, compiles cleanly to static HTML/CSS/JS. |
| Styling | Tailwind CSS v4 (`@tailwindcss/vite`) | CSS-first `@theme` design tokens, dark/light theme support, minimal bundle overhead. |
| UI / Charts / Motion | Lucide React, Recharts, Framer Motion | Crisp accessible icons, investigative charts, subtle motion respecting `prefers-reduced-motion`. |
| Testing | pytest + httpx (backend), Vitest + Testing Library (frontend) | Fast automated verification with fakes strictly confined to tests. |

## 3. Modular Backend Structure

Domain modules do not import or call each other directly; the orchestrator coordinates multi-stage execution:

- `app/core/` — Settings, error envelope, Argon2/JWT/CSRF/rate-limit helpers, secret-redacting logger.
- `app/db/` — SQLAlchemy base, engine/session factory (enabling SQLite `foreign_keys=ON`), ORM models.
- `app/providers/` — Abstract provider interfaces (`LLMProvider`, `VisionProvider`, `SearchProvider`, `ReverseImageProvider`, `LocalModelProvider`) and configuration status inspection. Real adapters and test fakes plug in here; **test fakes are never loaded at runtime**.
- `app/modules/auth/` — Auth endpoints, Pydantic schemas, service layer, `get_current_user` dependency.
- `app/modules/health/` — `GET /api/health` readiness endpoint.
- `app/modules/uploads/` — (Deliverable 2) Multipart upload handling and owner-only image serving.
- `app/modules/image_processing/` — (Deliverable 2) Pillow verification, safe re-encoding, UUID storage.
- `app/modules/exif/` — (Deliverable 2) EXIF extraction prior to re-encoding + offline GPS reverse geocoding.
- `app/modules/claims/` — (Deliverable 3) `spaCy` entity extraction + LLM structured claims & timezone date resolution.
- `app/modules/evidence/` — (Deliverable 3) Search queries, domain tiering, SSRF-safe page fetching, stance quote verification.
- `app/modules/verification/` — (Deliverable 4) Deterministic discrepancy, severity, verdict, and confidence rules.
- `app/modules/reports/` — (Deliverable 5) History queries, dashboard aggregations, printable/JSON views.
- `app/modules/orchestrator/` — (Deliverable 4) Stage progression, DB persistence, startup stale-job recovery.

## 4. Database Schema

All 7 tables use UUID primary keys (stored as portable 36-char UUID strings via SQLAlchemy `Uuid(as_uuid=False)`), ISO 8601 UTC timestamps, and cascading foreign keys:

- `users` (`id`, `name`, `email`, `password_hash`, `token_version`, `created_at`)
- `uploaded_images` (`id`, `user_id` FK→users, `storage_key`, `original_filename`, `content_type`, `width`, `height`, `format`, `size_bytes`, `created_at`)
- `verification_reports` (`id`, `user_id` FK→users, `image_id` FK→uploaded_images, `caption`, `source_url`, `timezone`, `status`, `stage`, `verdict`, `confidence`, `evidence_strength`, `mode`, `summary`, `explanation`, `vision_json`, `findings_json`, `discrepancies_json`, `limitations_json`, `error_code`, `error_message`, `created_at`, `completed_at`)
- `metadata_records` (`id`, `report_id` FK→verification_reports, `available`, `fields_json`, `created_at`)
- `extracted_claims` (`id`, `report_id` FK→verification_reports, `text`, `event`, `location`, `date_text`, `resolved_date`, `entities_json`, `created_at`)
- `evidence_sources` (`id`, `report_id` FK→verification_reports, `bucket`, `title`, `url`, `publisher`, `published_at`, `snippet`, `relevance`, `stance`, `source_tier`, `content_fetched`, `quoted_passage`, `created_at`)
- `analysis_history` (`id`, `report_id` FK→verification_reports, `stage`, `event`, `detail`, `created_at`)

## 5. Configuration Files

- `backend/.env` — Secrets and provider selection (never committed).
- `backend/config/scoring.json` — Confidence calculation weights (read by the deterministic engine in Deliverable 4).
- `backend/config/source_tiers.json` — Editable domain classification map (`OFFICIAL`, `TRUSTED_NEWS`, `OTHER`).
