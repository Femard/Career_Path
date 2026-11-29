from datetime import date


def test_certification_progress_lifecycle(client):
    today = date.today().isoformat()

    put_in_progress = client.put(
        "/api/certifications/aws-ai-practitioner/progress",
        json={"status": "in_progress"},
    )
    assert put_in_progress.status_code == 200
    prog1 = put_in_progress.json()
    assert prog1["status"] == "in_progress"
    assert prog1["startedAt"] == today
    assert prog1["obtainedAt"] is None

    put_obtained = client.put(
        "/api/certifications/aws-ai-practitioner/progress",
        json={"status": "obtained"},
    )
    assert put_obtained.status_code == 200
    prog2 = put_obtained.json()
    assert prog2["status"] == "obtained"
    assert prog2["startedAt"] == today
    assert prog2["obtainedAt"] == today

    listed = client.get("/api/certifications/progress")
    assert listed.status_code == 200
    rows = listed.json()
    assert len(rows) == 1
    assert rows[0]["certificationId"] == "aws-ai-practitioner"
    assert rows[0]["name"]

    detail = client.get("/api/certifications/aws-ai-practitioner")
    assert detail.status_code == 200
    assert detail.json()["progress"]["status"] == "obtained"


def test_certification_progress_validation_404_and_delete(client):
    bad_status = client.put(
        "/api/certifications/aws-ai-practitioner/progress",
        json={"status": "invalid"},
    )
    assert bad_status.status_code == 422

    unknown_put = client.put(
        "/api/certifications/inconnue/progress",
        json={"status": "todo"},
    )
    assert unknown_put.status_code == 404

    client.put(
        "/api/certifications/aws-ai-practitioner/progress",
        json={"status": "todo"},
    )
    deleted = client.delete("/api/certifications/aws-ai-practitioner/progress")
    assert deleted.status_code == 204
    assert deleted.content == b""

    assert client.get("/api/certifications/progress").json() == []
    assert client.delete("/api/certifications/aws-ai-practitioner/progress").status_code == 404
