# Career Path

## Ecosystem card

- Why: "créer une app qui me permet d'être un bon ingénieur dans le sens compétence mais aussi par rapport au
  marché du travail […] ne pas me retrouver sans travail, notamment à cause de l'IA, parce que j'ai manqué quelque
  chose" — un visualisateur de mes objectifs, formations et des métiers visés à moyen/long terme avec les salaires,
  des simulations de choix de vie et ce qu'ils impliquent, et surtout la recherche de formations, certifs et badges
  qui auront un impact sur ma carrière (montée en compétence, pas le CV / « savoir se vendre »)
- Role: personal career manager — timeline, AI objective paths, skills + gap analysis, learning resources,
  what-if simulations, market insights · Status: active · Single user (Matheo only)
- Depends on: Gemini Flash (default, `AI_PROVIDER=gemini`, `GEMINI_API_KEY`), Anthropic API or Ollama; Adzuna, YouTube Data API, arXiv; FastAPI backend
  (`backend/`) + Next.js frontend (`frontend/`), docker/nginx deploy (Oracle Cloud)
- Exposes: backend :8010 locally (`start-local.ps1`; :8000 inside docker, collides with the brain API), frontend :3000
- Brain domain(s) written: none
- Project log: none
- Workspace map: `../CLAUDE.md` (all apps, ports, integration rules)

See `README.md` for setup and features. Agent context (conventions, gotchas, verify): `.harness/context.md`.
