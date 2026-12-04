---
trigger: "when adding frontend HTTP requests or reading NEXT_PUBLIC_API_URL"
applies_to: "frontend/src/**"
confidence: 0.5
domain: ui
---
# Use lib/api.ts or pass authHeaders() and coalesce NEXT_PUBLIC_API_URL with ??
- Action: Send API requests through the axios client in `frontend/src/lib/api.ts` so `X-API-Key` headers and 401 logout handling apply automatically; if a direct `fetch()` is unavoidable, attach `authHeaders()` from `@/lib/auth`. Always resolve the base URL with `process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'` (never `||`), because Docker+Nginx production intentionally sets `NEXT_PUBLIC_API_URL=""` for same-origin requests.
- Evidence: task #56 — `frontend/src/app/page.tsx`'s direct `fetch('/api/config')` had to attach `authHeaders()`, handle 401 before calling `hydrate()`, and use `??` instead of `||` (as written in the plan) to preserve empty-string relative URLs in production.
