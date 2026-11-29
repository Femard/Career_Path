---
trigger: "when adding a @ttl_cache function or external API client in backend/app/services"
applies_to: "backend/**"
confidence: 0.5
domain: testing
---
# Clear new ttl_cache caches in conftest and stamp checked_at inside cached calls
- Action: Clear every new `@ttl_cache` function (and module-level token cache) inside `no_network` in `backend/tests/conftest.py`, patch its single network entry point to `_forbid_network`, and clear its env vars via `monkeypatch.delenv` (`ttl_cache` caches `None` too, and `pytest-asyncio` is not installed so async tests must use `asyncio.run(...)`). Stamp `checked_at` inside the cached function itself so cache hits retain the real collection date.
- Evidence: task #58 — `france_travail.clear_caches()` and `trajectories._salary.cache_clear()` were added to `conftest.py` alongside `_send` patching, with `checked_at` stamped inside each `@ttl_cache(86400)` function.
