import asyncio
import logging

from app.main import startup


def test_api_without_key_returns_401_when_key_set(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")

    resp = client.get("/api/skills/")

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Clé d'accès invalide ou manquante"


def test_api_with_wrong_key_returns_401(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")

    skills_resp = client.get("/api/skills/", headers={"X-API-Key": "mauvaise"})
    config_resp = client.get("/api/config", headers={"X-API-Key": "mauvaise"})

    assert skills_resp.status_code == 401
    assert config_resp.status_code == 401


def test_api_with_correct_key_returns_200(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")
    headers = {"X-API-Key": "cle-de-test"}

    list_resp = client.get("/api/skills/", headers=headers)
    create_resp = client.post(
        "/api/skills/",
        json={"name": "Python", "level": 3},
        headers=headers,
    )

    assert list_resp.status_code == 200
    assert create_resp.status_code == 201


def test_health_is_public_when_key_set(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")

    resp = client.get("/health")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_docs_disabled_when_key_set(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")

    for path in ("/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"):
        resp = client.get(path)
        assert resp.status_code == 404, f"Expected 404 for {path}, got {resp.status_code}"


def test_cors_preflight_not_blocked(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")

    resp = client.options(
        "/api/skills/",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert resp.status_code != 401


def test_401_has_cors_headers(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_KEY", "cle-de-test")

    resp = client.get("/api/skills/", headers={"Origin": "http://localhost:3000"})

    assert resp.status_code == 401
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_no_key_configured_means_no_auth(client):
    skills_resp = client.get("/api/skills/")
    openapi_resp = client.get("/openapi.json")
    docs_resp = client.get("/docs")

    assert skills_resp.status_code == 200
    assert openapi_resp.status_code == 200
    assert docs_resp.status_code == 200


def test_startup_logs_warning_when_no_key(monkeypatch, caplog):
    monkeypatch.setattr("app.main.create_tables", lambda: None)

    with caplog.at_level(logging.WARNING, logger="career_path"):
        asyncio.run(startup())

    assert any("APP_ACCESS_KEY non définie" in rec.message for rec in caplog.records)
