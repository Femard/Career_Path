---
trigger: "when writing pytest unit tests for async backend functions"
applies_to: "backend/tests/**"
confidence: 0.5
domain: testing
---
# Run async backend tests with asyncio.run instead of pytest-asyncio
- Action: Do not write `async def test_...` or `@pytest.mark.asyncio` in `backend/tests/` (`backend/requirements-dev.txt` only installs `pytest`, not `pytest-asyncio`); invoke coroutines directly via `asyncio.run(...)` or exercise async endpoints through the synchronous `client` (`TestClient`) fixture, and keep pure scoring/business logic synchronous.
- Evidence: task #57 — kept `compute_impact_score` pure and synchronous in `backend/app/services/resources/certifications.py` and exercised async certification endpoints through the `client` fixture in `backend/tests/test_certifications_api.py` without `pytest-asyncio`.
