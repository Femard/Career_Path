# ADR-0001: Per-scope France Travail client and SourcedValue provenance
- Status: accepted · Date: 2026-11-29 · Task: #58

## Context
The **Trajectoires** tab combines five France Travail APIs (ROMEO, ROME 4.0 Métiers/Compétences,
Marché du travail, Accès à l'emploi), Adzuna salaries, optional certification durations, and AI
estimates. France Travail requires subscribing to each API individually (distinct OAuth2 scopes),
and the app enforces a strict rule: every figure must show its source and collection date, AI
estimates must be labelled `"estimation IA"`, and missing data must never be defaulted or invented.

## Decision
Implement `backend/app/services/resources/france_travail.py` as an optional async client caching
OAuth2 `client_credentials` tokens **per API scope** (centralised in `SCOPES`/`PATHS`/`DOC_URLS`)
with no hard-coded title→ROME or default ROME/region fallbacks; a refused scope raises
`SourceUnavailable("france_travail:<api>")` so only that metric degrades. In `services/trajectories.py`,
wrap every metric in `SourcedValue {value, source, sourceUrl, checkedAt, estimated, note}` with
`checked_at` stamped inside `@ttl_cache(86400)` functions. Compute transition times by reading
`backend/app/data/certifications.json` directly (decoupled from PR #4's certifications module),
falling back to a single batched AI call (`estimate_transition_times`) or `value: null`.

## Alternatives considered
- Single OAuth2 token with all scopes — one unsubscribed API fails the entire token request.
- Hard-coded `_TITLE_TO_ROME` / `_DEFAULT_ROME` fallbacks — silently attaches wrong ROME codes and
  breaks the no-invented-data rule.
- Importing the certifications module directly — creates a hard dependency on unmerged PR #4.
- Raw numeric fields with UI-side labels — hides collection dates and blurs real vs AI estimates.

## Consequences
- + Partial failures degrade per-metric while keeping the star map usable and honestly sourced.
- + Centralised `SCOPES`/`PATHS` and defensive parsers turn upstream schema drift into logged `None`.
- - Up to 5 cold-start token requests (one per scope) and larger payloads from `SourcedValue` wrappers
  (nested `value: Any` dicts stay `snake_case`, e.g. `sample_size`, as `CamelModel` skips `Any`).
- - National (`NAT`/`FR`) market queries only; salary colour uses Adzuna mean (`avg`), not median.
