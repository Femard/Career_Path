def test_create_skill_uses_default_category_technical(client):
    resp = client.post("/api/skills/", json={"name": "Python", "level": 3})

    assert resp.status_code == 201
    data = resp.json()
    assert data["id"]
    assert data["name"] == "Python"
    assert data["level"] == 3
    assert data["category"] == "technical"


def test_create_duplicate_skill_returns_409(client):
    client.post("/api/skills/", json={"name": "Python", "level": 3})

    dup_resp = client.post("/api/skills/", json={"name": "Python", "level": 5})

    assert dup_resp.status_code == 409


def test_create_skill_with_out_of_range_level_returns_422(client):
    resp = client.post("/api/skills/", json={"name": "Go", "level": 6})

    assert resp.status_code == 422


def test_list_update_and_delete_skill(client):
    created = client.post("/api/skills/", json={"name": "Python", "level": 3}).json()

    list_resp = client.get("/api/skills/")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    update_resp = client.put(f"/api/skills/{created['id']}", json={"level": 4})
    assert update_resp.status_code == 200
    assert update_resp.json()["level"] == 4
    assert update_resp.json()["name"] == "Python"

    delete_resp = client.delete(f"/api/skills/{created['id']}")
    assert delete_resp.status_code == 204
    assert delete_resp.content == b""
    assert client.get("/api/skills/").json() == []


def test_update_and_delete_unknown_skill_return_404(client):
    put_resp = client.put("/api/skills/inconnu", json={"level": 4})
    delete_resp = client.delete("/api/skills/inconnu")

    assert put_resp.status_code == 404
    assert delete_resp.status_code == 404
