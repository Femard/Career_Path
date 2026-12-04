# ADR-0001: Static JSON certification catalog and sourced impact scoring
- Status: accepted · Date: 2026-11-29 · Task: #57
## Context
The certification radar ranks 25–40 AI certifications, badges, courses, and RNCP titles by career
impact while requiring every displayed number to carry a source and collection date, and AI estimates
to be flagged without fabricating missing figures. External sources (Adzuna, LLM) are optional and
rate-limited, and the single-user app has no DB migration framework.
## Decision
Store the catalog in a versioned, hand-editable file (`backend/app/data/certifications.json`)
validated by Pydantic at load time, persisting only user state in SQLite (`certification_progress`
keyed by catalog `certification_id`, no foreign key). Compute scores via a pure function
(`compute_impact_score` in `backend/app/services/resources/certifications.py`) across four weighted
components (`demand` 35%, `salary` 25%, `fit` 25%, `cost` 15%), each carrying `available`,
`estimated`, `source`, `source_url`, and `checked_at`. Filter before scoring to conserve quota:
`demand` uses Adzuna exact-phrase counts across FR/GB (24 h TTL cache, `Semaphore(4)`) with a single
batched, 24 h-cached LLM fallback (`estimated=True`); `salary` compares same-country same-currency
averages against the first visible objective (or default role) with no AI fallback. Unavailable
components are dropped and remaining weights renormalized, exposing `coverage` (0–1).
## Alternatives considered
- SQLite catalog table — adds migration/seed friction for manual price/URL curation and provenance.
- Live scraping / Credly / France Travail — brittle, out of scope, breaks offline/keyless usage.
- LLM fallback for missing salaries/costs or imputing 0 — violates no-fabrication and skews ranks.
- Score before filtering — spends up to 68 cold-cache Adzuna calls on filtered-out entries.
## Consequences
- + Manual catalog edits need no DB migration and keep explicit `source_url` / `checked_at`
    provenance; scoring is pure, deterministic, and offline-testable.
- + Missing external data degrades gracefully via weight renormalization (`coverage`) instead of
    500 errors or invented values.
- - Catalog prices/URLs can go stale until updated; renaming or deleting a catalog `id` can orphan
    rows in `certification_progress`.
- - Filtering before scoring varies `_ai_demand_estimates`'s `cert_ids` cache key, creating separate
    LLM cache entries per filter combination when Adzuna is unconfigured.
