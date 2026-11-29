import json

VALID_SIM = {
    "salary": {
        "currency": "EUR",
        "local_min": 40000,
        "local_avg": 50000,
        "local_max": 60000,
        "source": "adzuna",
    },
    "cost_of_living": {"monthly_budget_single": 1800},
    "skill_gap": {"existing": ["Python"], "missing": []},
    "transition_plan": [],
    "timeline_months": 12,
    "risks": [],
    "feasibility_score": 0.7,
    "summary": "ok",
}


def test_simulations_crud_and_not_found(client):
    create_resp = client.post(
        "/api/simulations/",
        json={
            "name": "Berlin",
            "targetRole": "Backend Engineer",
            "country": "Allemagne",
            "city": "Berlin",
        },
    )

    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["id"]
    assert created["status"] == "draft"
    assert created["targetRole"] == "Backend Engineer"

    get_resp = client.get(f"/api/simulations/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Berlin"

    assert client.get("/api/simulations/inconnu").status_code == 404

    delete_resp = client.delete(f"/api/simulations/{created['id']}")
    assert delete_resp.status_code == 204
    assert delete_resp.content == b""
    assert client.get(f"/api/simulations/{created['id']}").status_code == 404
    assert client.delete("/api/simulations/inconnu").status_code == 404


def test_generate_simulation_without_adzuna_keys_forces_llm_estimate(client, fake_ai):
    created = client.post(
        "/api/simulations/",
        json={
            "name": "Paris",
            "targetRole": "Backend Engineer",
            "country": "France",
            "city": "Paris",
        },
    ).json()
    calls = fake_ai(json.dumps(VALID_SIM))

    resp = client.post(f"/api/simulations/{created['id']}/generate")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ready"
    assert data["result"]["salary"]["source"] == "llm-estimate"
    assert data["result"]["costOfLiving"]["isLlmEstimate"] is True
    assert len(calls) == 1


def test_generate_simulation_persists_error_on_invalid_ai_json(client, fake_ai):
    created = client.post(
        "/api/simulations/",
        json={
            "name": "Paris",
            "targetRole": "Backend Engineer",
            "country": "France",
            "city": "Paris",
        },
    ).json()
    calls = fake_ai("pas du json", "toujours pas")

    resp = client.post(f"/api/simulations/{created['id']}/generate")

    assert resp.status_code == 422
    assert resp.json()["detail"].startswith("Erreur de parsing IA")
    assert len(calls) == 2

    persisted = client.get(f"/api/simulations/{created['id']}").json()
    assert persisted["status"] == "error"
    assert persisted["error"]
