# VeritasAI — Deployment Guide

## 1. Local Development (SQLite)

See [README.md](../README.md) for clean-clone Windows and macOS/Linux commands using SQLite and Vite's `/api` proxy.

## 2. Production Deployment (Docker Compose + PostgreSQL)

1. Copy `backend/.env.example` to `backend/.env` and configure:
   - `APP_ENV=production` (forces `COOKIE_SECURE=true` and disables interactive OpenAPI docs)
   - `JWT_SECRET` — strong random secret (minimum 32 chars):
     ```bash
     python -c "import secrets; print(secrets.token_urlsafe(48))"
     ```
   - `ALLOWED_ORIGINS` — your exact HTTPS origin(s), e.g. `https://veritas.example.com`
   - Optional live provider keys (`LLM_API_KEY`, `SEARCH_API_KEY`, `GOOGLE_CLOUD_VISION_API_KEY`)
2. Set a strong `POSTGRES_PASSWORD` environment variable.
3. Build and start services:
   ```bash
   docker compose up -d --build
   ```
4. Place a TLS-terminating reverse proxy (Caddy, Nginx, Traefik, or cloud load balancer) in front of the `frontend` service on HTTPS so `Secure` session cookies transmit safely.

## 3. Production Security Checklist

- [ ] `backend/.env` is **not** committed to git.
- [ ] `APP_ENV=production` and `JWT_SECRET` is ≥ 32 random characters.
- [ ] Site is served over HTTPS so `Secure` + `httpOnly` + `SameSite=Lax` cookies work end-to-end.
- [ ] Multi-worker deployments replace the in-memory sliding-window rate limiter with a shared store (e.g. Redis).
- [ ] Back up the PostgreSQL volume (`pgdata`) and private upload volume (`uploads`) regularly.
- [ ] Review and periodically update `backend/config/source_tiers.json` and `backend/config/scoring.json`.
- [ ] Note: Google Programmable Search (`google_cse`) ends **1 January 2027**; prefer `tavily` (default).
