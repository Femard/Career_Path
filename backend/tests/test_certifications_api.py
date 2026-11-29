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
    badges = client.get("/api/certifications/?type=badge")
    assert badges.status_code == 200
    assert len(badges.json()) > 0
    assert all(item["type"] == "badge" for item in badges.json())

    cpf = client.get("/api/certifications/?cpf=true")
    assert cpf.status_code == 200
    assert len(cpf.json()) > 0
    assert all(item["cpfEligible"] is True for item in cpf.json())

    affordable = client.get("/api/certifications/?max_cost=150")
    assert affordable.status_code == 200
    assert len(affordable.json()) > 0
    assert all(item["cost"] is not None and item["cost"] <= 150 for item in affordable.json())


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
