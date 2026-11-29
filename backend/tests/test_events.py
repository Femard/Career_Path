def test_create_event_returns_201_with_camel_case_fields(client):
    payload = {
        "type": "work",
        "title": "Dev",
        "startYear": 2020,
        "isCurrent": True,
    }

    resp = client.post("/api/events/", json=payload)

    assert resp.status_code == 201
    data = resp.json()
    assert data["id"]
    assert data["type"] == "work"
    assert data["title"] == "Dev"
    assert data["startYear"] == 2020
    assert data["isCurrent"] is True


def test_list_events_returns_events_sorted_by_start_year(client):
    client.post(
        "/api/events/",
        json={"type": "work", "title": "Senior", "startYear": 2023, "isCurrent": True},
    )
    client.post(
        "/api/events/",
        json={"type": "study", "title": "Master", "startYear": 2018, "endYear": 2020},
    )

    resp = client.get("/api/events/")

    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 2
    assert [item["startYear"] for item in items] == [2018, 2023]
    assert [item["title"] for item in items] == ["Master", "Senior"]


def test_update_event_changes_only_provided_fields(client):
    created = client.post(
        "/api/events/",
        json={"type": "work", "title": "Dev", "startYear": 2020, "isCurrent": True},
    ).json()

    resp = client.put(f"/api/events/{created['id']}", json={"title": "Senior"})

    assert resp.status_code == 200
    updated = resp.json()
    assert updated["id"] == created["id"]
    assert updated["title"] == "Senior"
    assert updated["type"] == "work"
    assert updated["startYear"] == 2020
    assert updated["isCurrent"] is True


def test_delete_event_removes_event_and_returns_204(client):
    created = client.post(
        "/api/events/",
        json={"type": "work", "title": "Dev", "startYear": 2020, "isCurrent": True},
    ).json()

    delete_resp = client.delete(f"/api/events/{created['id']}")

    assert delete_resp.status_code == 204
    assert delete_resp.content == b""
    assert client.get("/api/events/").json() == []


def test_update_and_delete_unknown_event_return_404(client):
    put_resp = client.put("/api/events/inconnu", json={"title": "Senior"})
    delete_resp = client.delete("/api/events/inconnu")

    assert put_resp.status_code == 404
    assert delete_resp.status_code == 404
