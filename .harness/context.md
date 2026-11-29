# Career_Path — agent context

Personal career manager: SVG career timeline, AI-generated objective paths, skills tracking + gap analysis,
learning resources (YouTube / arXiv / AI course suggestions), "what-if" simulations (country/city/role),
market insights. UI text, code comments and API error messages are **in French**: keep it that way.

## Stack
- **backend/**: FastAPI 0.115, SQLAlchemy 2 (sync), SQLite, Pydantic v2, httpx. AI via Anthropic SDK *or* Ollama (`AI_PROVIDER`).
- **frontend/**: Next.js 14 App Router, TypeScript (strict), Tailwind, Zustand, axios, framer-motion, recharts.
- **Deploy**: `docker-compose.yml` + `nginx/nginx.conf` (nginx :80 → frontend :3000 / backend :8000), `deploy.sh`.

## Run / verify
- Frontend: `cd frontend && npm ci && npm run dev` (:3000). `npm run lint`, `npm run build` (build also type-checks).
- Backend: `cd backend && python -m venv venv && pip install -r requirements.txt && uvicorn app.main:app --reload`.
  Copy `.env.example` → `.env`. Port 8000 collides with the brain API on this PC: `start-local.ps1` uses **8010**
  and sets `NEXT_PUBLIC_API_URL=http://localhost:8010`.
- Backend tests: `cd backend && pip install -r requirements-dev.txt && python -m pytest -q` (in-memory SQLite, AI + external APIs mocked, offline). Harness verify: lint, build, pytest.

## Directory map
- `backend/app/` — `main.py` (app, CORS, routers, `/health`, `/api/config`), `database.py`, `models.py`, `schemas.py`
- `backend/app/api/` — one router per resource: events, objectives, skills, resources, simulations, paths, market, trajectories
- `backend/app/services/ai_service.py` — every LLM prompt + JSON parsing; `services/resources/` — YouTube, arXiv, Adzuna, France Travail (`france_travail.py`, optional OAuth2 client with one scope per API), aggregator, cache; `services/trajectories.py` — Trajectoires star map + sourced metrics
- `frontend/src/app/` — single page (`page.tsx`) + layout; tabs/panels live in components
- `frontend/src/components/<Feature>/` — Dashboard, PathCanvas, Sidebar, Forms, Skills, Resources, Simulations, Market
- `frontend/src/lib/api.ts` — all HTTP calls (axios, `USE_MOCK` flag, mock data); `store/career-store.ts` — Zustand store
- `frontend/src/types/` — TS types mirroring backend schemas (`career.ts`, `resources.ts`, `simulation.ts`)

## Conventions
- Routers: `APIRouter(prefix="/api/<name>")`, `Depends(get_db)`, `_get_or_404` helper, `HTTPException` with French `detail`.
  AI endpoints map `ValueError` (bad JSON from LLM) → 422 and other exceptions → 500.
- Updates use `model_dump(exclude_unset=True)` + `setattr`. Schemas: `XCreate` / `XUpdate` / `XResponse`.
- AI calls go through `_call_ai_json(prompt, task=...)` (one automatic retry on parse failure). Add new prompts there, not in routers.
- External sources are optional: no key → the source is reported "unavailable" in the UI, the rest keeps working.
  Adzuna salaries are real; anything else is an AI estimate and must be labelled as such. Every Trajectoires number goes through `SourcedValue {value, source, sourceUrl, checkedAt, estimated}`.
- Frontend: `@/` path alias, function components, state in Zustand, API calls only via `lib/api.ts`.
  Long AI calls use `AI_TIMEOUT` (180 s, matches the nginx `proxy_read_timeout`).
- When you add a backend field, update `schemas.py`, `models.py`, and the matching `frontend/src/types/*.ts`.
- Tests: `backend/tests/`, override `get_db` via `app.dependency_overrides`, mock `ai_service._call_ai` (never `with TestClient(app)` — it runs startup `create_tables` on the real DB).

## Gotchas
- **No migrations (no Alembic)**: `create_all` never alters existing tables. When you add a column to an existing table,
  register it in `_REQUIRED_COLUMNS` in `database.py` (SQLite `ALTER TABLE` runs at startup).
- Uses deprecated `@app.on_event("startup")`; it still works.
- The frontend migrates old localStorage data to the server on first load. Don't break that path.
- `.claude/settings.local.json` is committed; `__pycache__/` was untracked during onboarding (it is in `.gitignore`).
- README says Claude model `claude-sonnet-4-6`; check `CLAUDE_MODEL` in `ai_service.py` before changing it.

## Untested
Frontend (no test runner, only lint + build). Backend not covered: `/api/paths`, `/api/market`, `/api/resources` (search/aggregator, YouTube/arXiv/Adzuna clients), `/compare`, `/gap-analysis`, `ensure_columns` migrations.
