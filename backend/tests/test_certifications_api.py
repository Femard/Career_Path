import json

from app.services.resources import adzuna


def test_list_certifications_handles_ai_failure_without_500(client):
    resp = client.get("/api/certifications/")

    assert resp.status_code == 200
    items = resp.json()
    assert 25 <= len(items) <= 40

    totals = [item["impact"]["total"] for item in items]
    non_null = [t for t in totals if t is not None]
    assert non_null == sorted(non_null, reverse=True)
    # Tous les None sont en fin de liste
    seen_none = False
    for t in totals:
        if t is None:
            seen_none = True
        else:
            assert not seen_none

    for item in items:
        demand = next(c for c in item["impact"]["components"] if c["key"] == "demand")
        assert demand["available"] is False


def test_list_certifications_filters(client):
    formations = client.get("/api/certifications/?type=formation")
    assert formations.status_code == 200
    assert len(formations.json()) > 0
    assert all(item["type"] == "formation" for item in formations.json())

    cpf = client.get("/api/certifications/?cpf=true")
    assert cpf.status_code == 200
    assert len(cpf.json()) > 0
    assert all(item["cpfEligible"] is True for item in cpf.json())

    affordable = client.get("/api/certifications/?max_cost=150")
    assert affordable.status_code == 200
    assert len(affordable.json()) > 0
    assert all(item["cost"] is not None and item["cost"] <= 150 for item in affordable.json())

    aws_only = client.get("/api/certifications/?publisher=aws")
    assert aws_only.status_code == 200
    assert len(aws_only.json()) > 0
    assert all("aws" in item["publisher"].lower() for item in aws_only.json())

    advanced = client.get("/api/certifications/?level=avance")
    assert advanced.status_code == 200
    assert len(advanced.json()) > 0
    assert all(item["level"] == "avance" for item in advanced.json())


def test_list_certifications_with_mocked_ai(client, fake_ai):
    fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "aws-ai-practitioner", "score": 80, "rationale": "Demande en hausse"}
                ]
            }
        )
    )

    resp = client.get("/api/certifications/?publisher=AWS&type=certification")
    assert resp.status_code == 200
    items = resp.json()
    target = next(i for i in items if i["id"] == "aws-ai-practitioner")
    demand = next(c for c in target["impact"]["components"] if c["key"] == "demand")
    assert demand["estimated"] is True
    assert demand["value"] == 80


def test_ai_demand_is_estimated_once_for_whole_catalog(client, fake_ai):
    calls = fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "aws-ai-practitioner", "score": 80, "rationale": "Demande en hausse"},
                    {"id": "gcp-pmle", "score": 65, "rationale": "Stable"},
                ]
            }
        )
    )

    def demand_of(item):
        return next(c for c in item["impact"]["components"] if c["key"] == "demand")["value"]

    def find(items, cert_id):
        return next(i for i in items if i["id"] == cert_id)

    full = client.get("/api/certifications/").json()
    filtered = client.get("/api/certifications/?publisher=AWS").json()
    detail = client.get("/api/certifications/aws-ai-practitioner").json()

    # Un seul appel IA (catalogue complet, mis en cache) et le même score partout
    assert len(calls) == 1
    assert "gcp-pmle" in calls[0]["prompt"] and "aws-ai-practitioner" in calls[0]["prompt"]
    assert demand_of(find(full, "aws-ai-practitioner")) == 80
    assert demand_of(find(filtered, "aws-ai-practitioner")) == 80
    assert demand_of(detail) == 80


def test_get_certification_with_mocked_adzuna_skips_ai(client, monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "x")
    monkeypatch.setenv("ADZUNA_APP_KEY", "y")

    async def fake_search(*args, **kwargs):
        return {
            "count": 42,
            "results": [
                {"salary_min": 60000, "salary_max": 70000},
                {"salary_min": 60000, "salary_max": 70000},
                {"salary_min": 60000, "salary_max": 70000},
            ],
        }

    monkeypatch.setattr(adzuna, "_search", fake_search)

    resp = client.get("/api/certifications/aws-ml-engineer-associate")
    assert resp.status_code == 200
    data = resp.json()
    demand = next(c for c in data["impact"]["components"] if c["key"] == "demand")
    assert demand["source"] == "Adzuna"
    assert demand["checkedAt"]
    assert demand["estimated"] is False


def test_get_unknown_certification_returns_404(client):
    resp = client.get("/api/certifications/inconnue")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Certification introuvable"


def test_get_certification_adzuna_salary_premium_and_error_degradation(client, monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "x")
    monkeypatch.setenv("ADZUNA_APP_KEY", "y")

    async def fake_search(query, country_code, city, per_page, *, phrase=False):
        salary = 72000 if phrase else 60000
        return {
            "count": 42,
            "results": [
                {"salary_min": salary, "salary_max": salary},
                {"salary_min": salary, "salary_max": salary},
                {"salary_min": salary, "salary_max": salary},
            ],
        }

    monkeypatch.setattr(adzuna, "_search", fake_search)

    resp = client.get("/api/certifications/aws-ml-engineer-associate")
    assert resp.status_code == 200
    by_key = {c["key"]: c for c in resp.json()["impact"]["components"]}
    assert by_key["demand"]["source"] == "Adzuna"
    assert by_key["salary"]["available"] is True
    assert by_key["salary"]["value"] == 100

    adzuna.get_certification_stats.cache_clear()
    adzuna.get_salary_stats.cache_clear()

    async def failing_search(*args, **kwargs):
        raise RuntimeError("Adzuna timeout")

    monkeypatch.setattr(adzuna, "_search", failing_search)
    degraded = client.get("/api/certifications/aws-ml-engineer-associate")
    assert degraded.status_code == 200
    degraded_by_key = {c["key"]: c for c in degraded.json()["impact"]["components"]}
    assert degraded_by_key["demand"]["available"] is False
    assert degraded_by_key["salary"]["available"] is False


def test_certifications_use_db_skills_and_objectives_for_fit(client):
    skill_resp = client.post("/api/skills/", json={"name": "MLOps", "level": 2, "targetLevel": 4})
    assert skill_resp.status_code == 201
    obj_resp = client.post(
        "/api/objectives/",
        json={"title": "Machine Learning Engineer", "location": "Paris", "color": "#3b82f6"},
    )
    assert obj_resp.status_code == 201

    resp = client.get("/api/certifications/aws-ml-engineer-associate")
    assert resp.status_code == 200
    fit = next(c for c in resp.json()["impact"]["components"] if c["key"] == "fit")
    assert fit["available"] is True
    assert fit["value"] == 65
    assert "MLOps" in fit["explanation"]
    assert "Machine Learning Engineer" in fit["explanation"]
