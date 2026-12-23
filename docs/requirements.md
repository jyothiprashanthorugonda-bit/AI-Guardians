# VeritasAI — Requirements Document

## 1. Product Purpose

Heading: **"Verify What You See. Trust What You Share."**

VeritasAI assists investigators, journalists, and everyday readers in evaluating whether an **image and its accompanying caption** are consistent. It targets three core patterns of visual misinformation:

1. **Manipulated visuals** (indicators treated strictly as hints, never sole proof).
2. **Old photos reused as new** (earlier appearances, EXIF date mismatches, temporal conflicts).
3. **Misleading captions / wrong context** (geospatial, event, or attribution mismatches).

## 2. Functional Requirements

| Area | Requirement | Deliverable |
|------|-------------|-------------|
| Authentication | Register, login, logout, profile read/update, password change, account deletion (with password confirmation and data/file purge) using `httpOnly` JWT cookie. | D1 |
| Health | `GET /api/health` returning DB status and whether `llm`, `search`, `reverse_image` providers are configured (no secrets exposed). | D1 |
| Upload & EXIF | Accept JPEG, PNG, WebP up to 10 MB and 40 megapixels; verify by decoding with Pillow; extract EXIF before re-encoding a safe display copy; store under random UUID outside public folders; owner-only retrieval. | D2 |
| Vision & Geolocation | Provider-agnostic vision adapter (`gemini` default, `openai`, optional Google Cloud Vision) for objects, landmarks, scene, OCR; local offline reverse-geocoding for EXIF GPS; optional reverse image search adapter. | D2 |
| Claims | `spaCy` (`en_core_web_sm`) NER for entities/locations/dates plus LLM claim structuring with timezone-aware relative date resolution (`today`/`yesterday`). | D3 |
| Evidence | Search adapter (`tavily` default, `duckduckgo` fallback via `ddgs`, optional `google_cse`), editable source tier config, SSRF-hardened page fetching, LLM stance tagging backed by exact quoted passages from fetched text. | D3 |
| Verdict Engine | Deterministic rule engine (`TRUE`, `MISLEADING`, `FALSE`, `INSUFFICIENT_EVIDENCE`), discrepancy types (`TEMPORAL`, `GEOSPATIAL`, `CONTEXTUAL`, `SOURCE`), severity levels (`LOW`, `MEDIUM`, `HIGH`), configurable uncalibrated preliminary score (0–95 clamped). | D4 |
| Reporting & Web App | Background orchestrator with persisted stages, History (search/filter/paginate/delete), Dashboard (Recharts), Settings, printable/JSON reports, Landing page without invented metrics. | D5 |

## 3. Non-Functional Requirements

- **Security:** Argon2 password hashing, rate limiting on auth/upload/analyze, Origin CSRF validation, restricted CORS, SSRF protection (DNS + redirect + private/loopback/link-local/metadata IP checks), prompt-injection isolation (all external inputs treated as data), plain-text rendering only, `rel="noopener noreferrer"` on `http/https` links, no secrets in logs.
- **Honesty & Transparency:** Never fabricate evidence, URLs, citations, verdicts, or confidence scores. `FAILED` (system error) and `INSUFFICIENT_EVIDENCE` (analysis completed, inconclusive) are strictly distinct. Missing EXIF is `UNKNOWN`, never evidence of manipulation.
- **Database Portability:** SQLite locally (with `PRAGMA foreign_keys=ON` enforced on every connection) and PostgreSQL-compatible SQLAlchemy 2.0 + Alembic migrations.
- **Accessibility & Responsiveness:** Responsive from 360px, WCAG AA contrast, keyboard navigation, visible focus states, labelled form controls, `prefers-reduced-motion` support, icon + text for verdicts (never color alone).
- **Privacy:** Never send EXIF GPS coordinates or user identity to search providers. Disclose third-party AI processing before submission.

## 4. Input Limits

- Image formats: JPEG, PNG, WebP (verified by Pillow decode, not extension)
- Max file size: 10 MB (`10 * 1024 * 1024` bytes)
- Max pixel count: 40 megapixels (`40_000_000` pixels)
- Caption length: 10–1,000 characters
- Password length: 8+ characters
- Resource isolation: accessing another user's resource returns `404`
