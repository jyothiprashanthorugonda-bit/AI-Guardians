# VeritasAI — API Contract

All endpoints are prefixed with `/api`. JSON uses `snake_case`. Timestamps are ISO 8601 UTC.

## Authentication & CSRF

- **Session:** Signed JWT stored in an `httpOnly`, `SameSite=Lax` cookie (`veritas_session`). `Secure=true` when `APP_ENV=production` or `COOKIE_SECURE=true`.
- **Token Revocation:** Each user row stores `token_version`. Changing password or logging out increments `token_version` to invalidate previously issued JWTs immediately.
- **CSRF Protection:** State-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) carrying an `Origin` header must match `ALLOWED_ORIGINS`. Requests from disallowed origins return `403`.
- **Ownership:** Accessing another user's resource returns `404` (never `403`, to avoid resource enumeration).

## Standard Error Shape

```json
{
  "error": {
    "code": "STRING",
    "message": "Human readable message",
    "details": {}
  }
}
```

## Endpoints

### Implemented in Deliverable 1

| Method | Path | Request Body | Response |
|--------|------|--------------|----------|
| `GET` | `/api/health` | — | `200 {status, database, providers: {llm, search, reverse_image}}` |
| `POST` | `/api/auth/register` | `{name, email, password}` | `201 User` |
| `POST` | `/api/auth/login` | `{email, password}` | `200 User` + sets cookie |
| `POST` | `/api/auth/logout` | — | `204` + clears cookie |
| `GET` | `/api/auth/me` | — | `200 User` |
| `PATCH` | `/api/auth/me` | `{name}` | `200 User` |
| `POST` | `/api/auth/password` | `{current_password, new_password}` | `204` (refreshes cookie, revokes older tokens) |
| `DELETE` | `/api/auth/me` | `{password}` | `204` (deletes user data & uploaded files, clears cookie) |

`User = {id, name, email, created_at}`

### Implemented in Deliverable 2

| Method | Path | Request / Notes | Response |
|--------|------|-----------------|----------|
| `POST` | `/api/verify/upload` | `multipart/form-data` field `file` (JPEG/PNG/WebP, ≤10 MB, ≤40 MP) | `201 {image_id, width, height, format, size_bytes}` |
| `GET` | `/api/images/{image_id}` | Owner only (`404` otherwise); `nosniff`, `private, no-store` | `200` image bytes |
| `GET` | `/api/images/{image_id}/metadata` | **Proposed additive endpoint** (owner only); read-only EXIF, offline geolocation, stored vision results & limitations | `200 ImageInspectionResponse` |
| `POST` | `/api/images/{image_id}/vision` | **Proposed additive endpoint** (owner only, rate limited); runs configured vision + optional reverse-image adapters and stores result | `200 ImageInspectionResponse` |

> **Contract note (Rule 7):** `POST /api/verify/upload` and `GET /api/images/{image_id}` strictly preserve the Part 1 contract. `GET /api/images/{image_id}/metadata` and `POST /api/images/{image_id}/vision` are additive endpoints introduced for Deliverable 2's standalone metadata and vision inspection without triggering paid provider calls on `GET` or bloating `/verify/upload`.

### Implemented in Deliverables 3–5

| Method | Path | Response |
|--------|------|----------|
| `POST` | `/api/verify/analyze` | `202 {report_id, status}` (SSRF-checks `source_url`, validates owner, schedules background pipeline) |
| `GET` | `/api/verify/history?page&page_size&q&verdict` | `200 {items, total, page, page_size}` (declared BEFORE `/{report_id}`) |
| `GET` | `/api/verify/{report_id}` | `200 Report` (`report_id` typed as `UUID`, owner only) |
| `DELETE` | `/api/verify/{report_id}` | `204` (owner only) |
| `GET` | `/api/dashboard/stats` | `200 {total, by_verdict, failed, recent, daily_counts}` (14-day series) |
| `POST` | `/api/chat` | **Proposed additive endpoint** (authenticated, rate limited); `{message, history?}` → `200 {reply, mode, model, limitations}`. Uses `OPENAI_API_KEY` + `OPENAI_CHAT_MODEL` on the backend only; returns `mode: "DEVELOPMENT"` if unconfigured, or `mode: "LOCAL"` (with an explicit limitation notice) grounded in stored reports on OpenAI `429 insufficient_quota`. |

> **Routing note:** `GET /api/verify/history` will be declared before `GET /api/verify/{report_id}`, with `report_id` typed as `UUID`.
