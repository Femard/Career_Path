---
trigger: "when adding a @ttl_cache-decorated function in backend services or switching mocks mid-test"
applies_to: "backend/**"
confidence: 0.5
domain: testing
---
# Clear every @ttl_cache function in conftest.no_network
- Action: Whenever you decorate an async helper with `@ttl_cache` from `app.services.resources.cache`, call `<fn>.cache_clear()` inside the `autouse` `no_network` fixture in `backend/tests/conftest.py` (and call `cache_clear()` manually inside a test if you re-monkeypatch the underlying client between requests), so module-level cached mock responses do not leak across tests.
- Evidence: task #57 — added `adzuna.get_certification_stats.cache_clear()` and `certifications._ai_demand_estimates.cache_clear()` in `backend/tests/conftest.py`, and cleared Adzuna caches mid-test in `backend/tests/test_certifications_api.py` before asserting degraded error handling.
