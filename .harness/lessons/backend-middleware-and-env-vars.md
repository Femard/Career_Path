---
trigger: "when adding middleware or env-var-gated behavior in the FastAPI backend"
applies_to: "backend/**"
confidence: 0.5
domain: api
---
# Register middleware before CORSMiddleware and isolate env vars in conftest
- Action: Register custom HTTP middleware before `app.add_middleware(CORSMiddleware, ...)` in `backend/app/main.py` (Starlette executes the last-added middleware outermost, so CORS must wrap auth/guard middleware for browsers to read 4xx responses). Read toggleable env vars per request rather than at import time, and clear any new env var in `backend/tests/conftest.py`'s autouse `no_network` fixture because `main.py` calls `load_dotenv()` on import.
- Evidence: task #56 — `require_access_key` had to be registered before `CORSMiddleware` so 401 responses carry `Access-Control-Allow-Origin`, reads `APP_ACCESS_KEY` per request for `monkeypatch.setenv` tests, and `conftest.py` clears `APP_ACCESS_KEY` to prevent a local `backend/.env` from breaking existing pytest tests.
