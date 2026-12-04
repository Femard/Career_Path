# ADR-0001: Single-user API key authentication via global middleware
- Status: accepted · Date: 2026-11-29 · Task: #56

## Context
Career Path is a single-user personal app deployed publicly behind nginx, with no user accounts.
All `/api/*` endpoints (including future routers) and OpenAPI docs must be protected in production
without adding friction to local dev or breaking offline tests where the FastAPI app is imported once.

## Decision
Protect the API with an optional shared secret (`APP_ACCESS_KEY`) sent in `X-API-Key` and verified
with `secrets.compare_digest` in a global HTTP middleware (`require_access_key` in `backend/app/main.py`).
The middleware reads `APP_ACCESS_KEY` per request, leaves `/health` and `OPTIONS` open, returns `404`
for `/docs`, `/redoc`, and `/openapi.json`, and `401` on `/api` and `/api/*` when invalid (an empty key
disables auth with a startup warning). It is registered *before* `CORSMiddleware` so CORS wraps it and
`401` responses carry CORS headers. On the frontend (`lib/auth.ts`, `lib/api.ts`, `app/page.tsx`), the
key is stored in `localStorage`, attached via an axios interceptor and `authHeaders()` on `/api/config`,
and any `401` clears it and dispatches `career-path:unauthorized` to render `AccessKeyScreen`; Zustand
`hydrate()` runs only after `/api/config` does not return `401`.

## Alternatives considered
- Per-router FastAPI `Depends(...)` — easy to omit on future routers and does not cover OpenAPI paths.
- `FastAPI(docs_url=None)` at import time — cannot toggle docs dynamically via `monkeypatch.setenv` in pytest.
- User accounts / JWT / sessions — unnecessary complexity for a single-user application.
- Nginx HTTP Basic Auth — awkward logout UX and untestable inside the FastAPI test suite.

## Consequences
- + Future `/api/*` routers are protected automatically; local dev and existing tests stay unchanged.
- + Middleware ordering guarantees browsers receive CORS headers on `401` and display the key screen.
- - Fails open if `APP_ACCESS_KEY` is omitted in production (mitigated only by a startup warning).
- - Key in `localStorage` is exposed to XSS and sent in headers: requires HTTPS and strict `CORS_ORIGINS`.
- - No rate limiting or multi-user support; any direct `fetch()` outside `lib/api.ts` must pass `authHeaders()`.
