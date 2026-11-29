def test_create_objective_defaults_to_visible_with_no_path(client):
    payload = {
        "title": "Staff Engineer",
        "location": "Paris",
        "color": "#2563eb",
    }

    resp = client.post("/api/objectives/", json=payload)

    assert resp.status_code == 201
    data = resp.json()
    assert data["id"]
    assert data["title"] == "Staff Engineer"
    assert data["location"] == "Paris"
    assert data["color"] == "#2563eb"
    assert data["isVisible"] is True
    assert data["pathData"] is None


def test_patch_objective_visibility_keeps_other_fields(client):
    created = client.post(
        "/api/objectives/",
        json={"title": "Staff Engineer", "location": "Paris", "color": "#2563eb"},
    ).json()

    resp = client.patch(f"/api/objectives/{created['id']}", json={"isVisible": False})

    assert resp.status_code == 200
    updated = resp.json()
    assert updated["isVisible"] is False
    assert updated["title"] == "Staff Engineer"
    assert updated["location"] == "Paris"
    assert updated["color"] == "#2563eb"


def test_patch_objective_path_data_round_trips(client):
    created = client.post(
        "/api/objectives/",
        json={"title": "CTO", "location": "Lyon", "color": "#10b981"},
    ).json()
    path_data = {
        "steps": [{"type": "job", "title": "Tech Lead", "duration_months": 24}],
        "market_insights": "Forte demande",
        "confidence_score": 0.85,
        "currency": "EUR",
    }

    patch_resp = client.patch(
        f"/api/objectives/{created['id']}",
        json={"pathData": path_data},
    )

    assert patch_resp.status_code == 200
    assert patch_resp.json()["pathData"] == path_data

    listed = client.get("/api/objectives/").json()
    assert len(listed) == 1
    assert listed[0]["pathData"] == path_data


def test_delete_objective_removes_item_and_returns_204(client):
    created = client.post(
        "/api/objectives/",
        json={"title": "CTO", "location": "Lyon", "color": "#10b981"},
    ).json()

    delete_resp = client.delete(f"/api/objectives/{created['id']}")

    assert delete_resp.status_code == 204
    assert delete_resp.content == b""
    assert client.get("/api/objectives/").json() == []


def test_patch_unknown_objective_returns_404(client):
    resp = client.patch("/api/objectives/inconnu", json={"isVisible": False})

    assert resp.status_code == 404
