---
trigger: "when exposing raw dicts inside a CamelModel field typed as Any or dict"
applies_to: "*"
confidence: 0.5
domain: api
---
# Match raw snake_case keys inside CamelModel Any/dict fields
- Action: `CamelModel` (`alias_generator=to_camel`) aliases Pydantic model attributes to camelCase but leaves keys inside raw dicts stored in `Any` or `dict` fields untouched. Either model inner payloads as nested `CamelModel` subclasses or declare the exact `snake_case` keys in `frontend/src/types/*.ts`.
- Evidence: task #58 — `SourcedValue.value` wrapped Adzuna salary dicts containing `sample_size`, requiring `SalaryValue` in `frontend/src/types/trajectories.ts` to keep `sample_size` in snake_case while outer `SourcedValue` fields used `sourceUrl`/`checkedAt`.
