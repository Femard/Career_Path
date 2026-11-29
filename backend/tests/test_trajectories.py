import asyncio
from datetime import date
import json
from pathlib import Path

from app.models import CareerEventModel, SkillModel
from app.services import ai_service, trajectories
from app.services.resources import adzuna, france_travail
from app.services.resources.base import SourceUnavailable


def _seed_current_job(db_session, title="Ingénieur logiciel", skills=None):
    ev = CareerEventModel(
        type="work",
        title=title,
        institution="Acme",
        start_year=2022,
        is_current=True,
    )
    db_session.add(ev)
    for name in skills or []:
        db_session.add(SkillModel(name=name, category="technical", level=3))
    db_session.commit()


def test_match_skills_normalise():
    common, missing = trajectories.match_skills(
        [
            "Développer en Python",
            "Déployer avec Docker",
            "Gérer une équipe",
            "Concevoir une architecture",
        ],
        ["python", "DOCKER", "C"],
    )
    assert common == ["Développer en Python", "Déployer avec Docker"]
    assert missing == ["Gérer une équipe", "Concevoir une architecture"]


def test_pick_current_event():
    study = CareerEventModel(type="study", title="Master", start_year=2024, is_current=True)
    old_job = CareerEventModel(type="work", title="Junior", start_year=2018, end_year=2020, is_current=False)
    cur_job = CareerEventModel(type="work", title="Senior", start_year=2021, is_current=True)
    recent_job = CareerEventModel(type="work", title="Lead", start_year=2022, end_year=2023, is_current=False)

    assert trajectories.pick_current_event([study]) is None
    assert trajectories.pick_current_event([study, old_job, cur_job, recent_job]).title == "Senior"
    assert trajectories.pick_current_event([study, old_job, recent_job]).title == "Lead"


def test_temps_certifications_present(tmp_path):
    cert_file = tmp_path / "certs.json"
    cert_file.write_text(
        json.dumps(
            [
                {
                    "id": "c1",
                    "name": "Cert Docker",
                    "skills": ["docker"],
                    "duration_hours": 20,
                    "source_url": "https://example.com/docker",
                    "checked_at": "2026-01-10",
                },
                {
                    "id": "c2",
                    "name": "Cert K8s",
                    "skills": ["kubernetes"],
                    "duration_hours": 30,
                    "source_url": "https://example.com/k8s",
                    "checked_at": "2026-01-05",
                },
            ]
        ),
        encoding="utf-8",
    )

    res = trajectories.estimate_time_from_certifications(["docker", "kubernetes"], cert_file)
    assert res is not None
    assert res["hours"] == 50
    assert res["covered"] == 2
    assert res["total"] == 2
    assert res["checked_at"] == "2026-01-05"


def test_temps_certifications_duree_inconnue(tmp_path):
    cert_file = tmp_path / "certs.json"
    cert_file.write_text(
        json.dumps([{"id": "c1", "name": "Cert Docker", "skills": ["docker"], "duration_hours": None}]),
        encoding="utf-8",
    )
    assert trajectories.estimate_time_from_certifications(["docker"], cert_file) is None


def test_temps_sans_fichier(tmp_path, monkeypatch):
    absent = tmp_path / "absent.json"
    assert trajectories.estimate_time_from_certifications(["docker"], absent) is None

    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", absent)
    assert trajectories.estimate_time_from_certifications(["docker"]) is None


def test_route_sans_poste(client):
    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["currentTitle"] is None
    assert data["nodes"] == []
    assert data["message"]


def test_route_sans_credentials(client, db_session, fake_ai, tmp_path, monkeypatch):
    _seed_current_job(db_session, skills=["Python"])
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")
    fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "ai:ml-engineer", "months": 9},
                    {"id": "ai:mlops-engineer", "months": 8},
                    {"id": "ai:data-scientist", "months": 10},
                    {"id": "ai:ingenieur-ia", "months": 12},
                ]
            }
        )
    )

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    data = resp.json()

    sources_down = {s["source"] for s in data["unavailableSources"]}
    assert "france_travail" in sources_down
    assert len(data["nodes"]) == 5

    current = data["nodes"][0]
    assert current["kind"] == "current"
    ai_nodes = [n for n in data["nodes"] if n["kind"] == "ai_target"]
    assert len(ai_nodes) == 4
    for node in ai_nodes:
        assert node["romeCode"] is None
        assert node["competences"]["value"] is None
        assert node["competences"]["note"]
        assert node["estimatedTime"]["estimated"] is True
        assert node["estimatedTime"]["source"] == "estimation IA"
        assert node["estimatedTime"]["value"]["months"] is not None

    sourced_fields = (
        "romeMatch",
        "competences",
        "estimatedTime",
        "salary",
        "tension",
        "offers",
        "accessRate",
    )
    expected_keys = {"value", "source", "sourceUrl", "checkedAt", "estimated", "note"}
    for node in data["nodes"]:
        for field in sourced_fields:
            assert set(node[field].keys()) == expected_keys


def _mock_france_travail(monkeypatch, competences_error=None):
    romeo_map = {
        "Ingénieur logiciel": {
            "code_rome": "M1805",
            "libelle_rome": "Études et développement informatique",
            "libelle_appellation": "Ingénieur logiciel",
            "score": 0.92,
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/romeo",
        },
        "ML engineer": {
            "code_rome": "M1405",
            "libelle_rome": "Data science et intelligence artificielle",
            "libelle_appellation": "ML engineer",
            "score": 0.88,
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/romeo",
        },
        "MLOps engineer": {
            "code_rome": "M1805",
            "libelle_rome": "Études et développement informatique",
            "libelle_appellation": "MLOps engineer",
            "score": 0.81,
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/romeo",
        },
        "data scientist": {
            "code_rome": "M1405",
            "libelle_rome": "Data science et intelligence artificielle",
            "libelle_appellation": "Data scientist",
            "score": 0.95,
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/romeo",
        },
        "ingénieur IA": {
            "code_rome": "M1405",
            "libelle_rome": "Data science et intelligence artificielle",
            "libelle_appellation": "Ingénieur IA",
            "score": 0.90,
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/romeo",
        },
    }
    metier_map = {
        "M1805": {
            "code": "M1805",
            "libelle": "Études et développement informatique",
            "mobilites": [
                {"code": "M1806", "libelle": "Conseil et maîtrise d'ouvrage en SI"},
                {"code": "M1810", "libelle": "Production et exploitation de systèmes"},
            ],
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/metiers",
        },
        "M1806": {
            "code": "M1806",
            "libelle": "Conseil et maîtrise d'ouvrage en SI",
            "mobilites": [{"code": "M1402", "libelle": "Conseil en organisation"}],
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/metiers",
        },
        "M1810": {
            "code": "M1810",
            "libelle": "Production et exploitation de systèmes",
            "mobilites": [],
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/metiers",
        },
    }

    async def fake_romeo(title):
        return romeo_map.get(title)

    async def fake_metier(code):
        return metier_map.get(code)

    async def fake_competences(code):
        if competences_error is not None:
            raise competences_error
        return {
            "code": code,
            "competences": ["Développer en Python", "Deep Learning"],
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/competences",
        }

    async def fake_market(code):
        return {
            "offres": 1200,
            "tension": 3.4,
            "periode": "2025T4",
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/marche",
        }

    async def fake_access(code):
        return {
            "taux": 62.5,
            "periode": "2025T4",
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/acces",
        }

    monkeypatch.setattr(france_travail, "romeo_predict", fake_romeo)
    monkeypatch.setattr(france_travail, "get_metier", fake_metier)
    monkeypatch.setattr(france_travail, "get_competences", fake_competences)
    monkeypatch.setattr(france_travail, "get_market_stats", fake_market)
    monkeypatch.setattr(france_travail, "get_access_rate", fake_access)


def test_route_france_travail_mocke(client, db_session, fake_ai, tmp_path, monkeypatch):
    _seed_current_job(db_session, skills=["Python"])
    _mock_france_travail(monkeypatch)
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")
    fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "M1806", "months": 4},
                    {"id": "M1810", "months": 5},
                    {"id": "M1402", "months": 8},
                    {"id": "M1405", "months": 10},
                ]
            }
        )
    )

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    nodes_by_id = {n["id"]: n for n in resp.json()["nodes"]}

    assert nodes_by_id["M1805"]["hops"] == 0
    assert nodes_by_id["M1805"]["parentId"] is None
    assert "MLOps engineer" in nodes_by_id["M1805"]["aiTargetTitles"]

    assert nodes_by_id["M1806"]["hops"] == 1
    assert nodes_by_id["M1806"]["parentId"] == "M1805"
    assert nodes_by_id["M1810"]["hops"] == 1
    assert nodes_by_id["M1402"]["hops"] == 2
    assert nodes_by_id["M1402"]["parentId"] == "M1806"

    assert nodes_by_id["M1405"]["kind"] == "ai_target"
    assert nodes_by_id["M1405"]["hops"] is None
    assert set(nodes_by_id["M1405"]["aiTargetTitles"]) == {
        "ML engineer",
        "data scientist",
        "ingénieur IA",
    }
    assert nodes_by_id["M1405"]["competences"]["value"] == {
        "common": ["Développer en Python"],
        "missing": ["Deep Learning"],
    }
    assert nodes_by_id["M1405"]["offers"]["value"] == 1200
    assert nodes_by_id["M1405"]["tension"]["source"].startswith("France Travail")
    assert nodes_by_id["M1405"]["tension"]["checkedAt"] == "2026-02-01"


def test_route_scope_refuse_seulement_cette_donnee(client, db_session, fake_ai, tmp_path, monkeypatch):
    _seed_current_job(db_session, skills=["Python"])
    _mock_france_travail(
        monkeypatch,
        competences_error=SourceUnavailable("france_travail:competences", "scope refusé"),
    )
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")
    fake_ai(json.dumps({"estimates": []}))

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    data = resp.json()

    sources = {s["source"] for s in data["unavailableSources"]}
    assert "france_travail:competences" in sources
    for node in data["nodes"]:
        assert node["competences"]["value"] is None
        assert node["offers"]["value"] == 1200


def test_temps_ia_echec(client, db_session, fake_ai, tmp_path, monkeypatch):
    _seed_current_job(db_session, skills=["Python"])
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")
    fake_ai()  # file vide -> erreur lors de l'appel

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    ai_nodes = [n for n in resp.json()["nodes"] if n["kind"] == "ai_target"]
    assert len(ai_nodes) == 4
    for node in ai_nodes:
        assert node["estimatedTime"]["value"] is None
        assert node["estimatedTime"]["note"] == "Estimation IA indisponible"


def test_temps_via_certifications(client, db_session, fake_ai, tmp_path, monkeypatch):
    _seed_current_job(db_session, skills=["Python"])
    _mock_france_travail(monkeypatch)
    cert_file = tmp_path / "certs.json"
    cert_file.write_text(
        json.dumps(
            [
                {
                    "id": "dl-1",
                    "name": "Deep Learning Specialization",
                    "skills": ["Deep Learning"],
                    "duration_hours": 42,
                    "source_url": "https://example.com/dl",
                    "checked_at": "2026-02-02",
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", cert_file)
    calls = fake_ai()  # ne doit pas être appelé car toutes les cibles sont couvertes

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    assert calls == []

    nodes_by_id = {n["id"]: n for n in resp.json()["nodes"]}
    target = nodes_by_id["M1405"]
    assert target["estimatedTime"]["estimated"] is False
    assert target["estimatedTime"]["value"]["hours"] == 42


def test_estimate_transition_times_filtre(fake_ai):
    calls = fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "M1405", "months": 500},
                    {"id": "M1806", "months": True},
                    {"id": "inconnu", "months": 4},
                ]
            }
        )
    )

    res = asyncio.run(
        ai_service.estimate_transition_times(
            "Ingénieur logiciel",
            [
                {"id": "M1405", "label": "ML engineer", "missing": ["PyTorch"]},
                {"id": "M1806", "label": "Conseil SI", "missing": []},
            ],
        )
    )
    assert res == {"M1405": 120}
    assert len(calls) == 1

    assert asyncio.run(ai_service.estimate_transition_times("Ingénieur logiciel", [])) == {}
    assert len(calls) == 1


def test_match_skills_cas_limites():
    common, missing = trajectories.match_skills(
        [
            "Machine-Learning (ML)",
            "Développement C++",
            "Python",
            "JavaScript",
        ],
        ["machine learning", "c++", "Python et FastAPI", "Java"],
    )
    assert common == ["Machine-Learning (ML)", "Développement C++", "Python"]
    assert missing == ["JavaScript"]


def test_pick_current_event_departage():
    cur_old = CareerEventModel(type="work", title="Dev", start_year=2019, is_current=True)
    cur_new = CareerEventModel(type="work", title="Tech Lead", start_year=2023, is_current=True)
    assert trajectories.pick_current_event([cur_old, cur_new]).title == "Tech Lead"

    ended_1 = CareerEventModel(type="work", title="A", start_year=2019, end_year=2021, is_current=False)
    ended_2 = CareerEventModel(type="work", title="B", start_year=2020, end_year=None, is_current=False)
    ended_3 = CareerEventModel(type="work", title="C", start_year=2018, end_year=2022, is_current=False)
    assert trajectories.pick_current_event([ended_1, ended_2, ended_3]).title == "C"


def test_temps_certifications_glouton_et_json_invalide(tmp_path):
    assert trajectories.estimate_time_from_certifications([], tmp_path / "x.json") is None

    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{pas json", encoding="utf-8")
    assert trajectories.estimate_time_from_certifications(["docker"], bad_file) is None

    cert_file = tmp_path / "greedy.json"
    cert_file.write_text(
        json.dumps(
            [
                {
                    "id": "c1",
                    "name": "Cert A",
                    "skills": ["python", "docker"],
                    "duration_hours": 25,
                    "source_url": "https://example.com/a",
                    "checked_at": "2026-02-10",
                },
                {
                    "id": "c2",
                    "name": "Cert B",
                    "skills": ["docker"],
                    "duration_hours": 20,
                    "source_url": "https://example.com/b",
                    "checked_at": "2026-02-01",
                },
                {
                    "id": "c3",
                    "name": "Cert C",
                    "skills": ["kubernetes"],
                    "duration_hours": 30,
                    "source_url": "https://example.com/c",
                    "checked_at": "2026-02-05",
                },
            ]
        ),
        encoding="utf-8",
    )

    res = trajectories.estimate_time_from_certifications(
        ["python", "docker", "kubernetes"], cert_file
    )
    assert res == {
        "hours": 55,
        "certifications": ["Cert A", "Cert C"],
        "covered": 3,
        "total": 3,
        "source_url": "https://example.com/a",
        "checked_at": "2026-02-05",
    }
    assert trajectories.estimate_time_from_certifications(["rust"], cert_file) is None


def test_route_uniquement_study_sans_work(client, db_session):
    db_session.add(
        CareerEventModel(
            type="study",
            title="Master IA",
            institution="Université",
            start_year=2024,
            is_current=True,
        )
    )
    db_session.commit()

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["currentTitle"] is None
    assert data["nodes"] == []
    assert "work" in data["message"]


def test_route_intitule_non_reconnu_sans_rome_par_defaut(
    client, db_session, fake_ai, tmp_path, monkeypatch
):
    _seed_current_job(db_session, title="Intitulé très exotique", skills=["Python"])
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")

    async def _romeo_none(_title):
        return None

    monkeypatch.setattr(france_travail, "romeo_predict", _romeo_none)
    fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "ai:ml-engineer", "months": 6},
                    {"id": "ai:mlops-engineer", "months": 6},
                    {"id": "ai:data-scientist", "months": 8},
                    {"id": "ai:ingenieur-ia", "months": 9},
                ]
            }
        )
    )

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    nodes = resp.json()["nodes"]
    assert len(nodes) == 5

    current = nodes[0]
    assert current["id"] == "current"
    assert current["romeCode"] is None
    assert current["romeMatch"]["value"] is None
    assert current["romeMatch"]["note"] == "Intitulé non reconnu par ROMEO"
    assert current["competences"]["value"] is None
    assert current["offers"]["value"] is None
    assert current["estimatedTime"]["note"] == "Poste actuel"


def test_route_salaires_adzuna_et_repli_none(
    client, db_session, fake_ai, tmp_path, monkeypatch
):
    _seed_current_job(db_session, title="Ingénieur logiciel", skills=["Python"])
    _mock_france_travail(monkeypatch)
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")

    async def _fake_salary_stats(role, country="france"):
        if role == "Ingénieur logiciel":
            return {
                "min": 42000,
                "avg": 55000,
                "max": 72000,
                "currency": "EUR",
                "sample_size": 35,
            }
        return None

    monkeypatch.setattr(adzuna, "get_salary_stats", _fake_salary_stats)
    fake_ai(json.dumps({"estimates": []}))

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    nodes_by_id = {n["id"]: n for n in resp.json()["nodes"]}

    current_sal = nodes_by_id["M1805"]["salary"]
    assert current_sal["value"] == {
        "min": 42000,
        "avg": 55000,
        "max": 72000,
        "currency": "EUR",
        "sample_size": 35,
    }
    assert current_sal["source"] == "Adzuna"
    assert current_sal["sourceUrl"] == "https://www.adzuna.fr"
    assert current_sal["checkedAt"] == date.today().isoformat()
    assert current_sal["estimated"] is False

    missing_sal = nodes_by_id["M1806"]["salary"]
    assert missing_sal["value"] is None
    assert missing_sal["note"] == "Pas assez d'offres salariées sur Adzuna"


def test_route_limites_sauts_et_cycles(
    client, db_session, fake_ai, tmp_path, monkeypatch
):
    _seed_current_job(db_session, title="Ingénieur logiciel", skills=["Python"])
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", tmp_path / "absent.json")

    async def _fake_romeo(title):
        if title == "Ingénieur logiciel":
            return {
                "code_rome": "M1805",
                "libelle_rome": "Dev",
                "libelle_appellation": "Dev",
                "score": 0.9,
                "checked_at": "2026-02-01",
                "source_url": "https://francetravail.io/romeo",
            }
        return None

    async def _fake_metier(code):
        if code == "M1805":
            return {
                "code": "M1805",
                "libelle": "Dev",
                "mobilites": [
                    {"code": f"H1_{i}", "libelle": f"Hop1 {i}"} for i in range(8)
                ],
                "checked_at": "2026-02-01",
                "source_url": "https://francetravail.io/metiers",
            }
        if code == "H1_0":
            return {
                "code": "H1_0",
                "libelle": "Hop1 0",
                "mobilites": [
                    {"code": "M1805", "libelle": "Cycle courant"},
                    {"code": "H1_1", "libelle": "Cycle hop1"},
                    {"code": "H2_A", "libelle": "Hop2 A"},
                    {"code": "H2_B", "libelle": "Hop2 B"},
                    {"code": "H2_C", "libelle": "Hop2 C"},
                ],
                "checked_at": "2026-02-01",
                "source_url": "https://francetravail.io/metiers",
            }
        return {
            "code": code,
            "libelle": code,
            "mobilites": [],
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/metiers",
        }

    async def _fake_comp(code):
        return {"code": code, "competences": [], "checked_at": "2026-02-01", "source_url": "u"}

    async def _fake_mkt(code):
        return {"offres": 10, "tension": 1.0, "periode": "2025T4", "checked_at": "2026-02-01", "source_url": "u"}

    async def _fake_acc(code):
        return {"taux": 50.0, "periode": "2025T4", "checked_at": "2026-02-01", "source_url": "u"}

    monkeypatch.setattr(france_travail, "romeo_predict", _fake_romeo)
    monkeypatch.setattr(france_travail, "get_metier", _fake_metier)
    monkeypatch.setattr(france_travail, "get_competences", _fake_comp)
    monkeypatch.setattr(france_travail, "get_market_stats", _fake_mkt)
    monkeypatch.setattr(france_travail, "get_access_rate", _fake_acc)
    fake_ai(json.dumps({"estimates": []}))

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    nodes = resp.json()["nodes"]
    hop1_ids = [n["id"] for n in nodes if n["hops"] == 1]
    hop2_ids = [n["id"] for n in nodes if n["hops"] == 2]
    assert len(hop1_ids) == trajectories.MAX_HOP1
    assert hop2_ids == ["H2_A", "H2_B"]


def test_route_temps_mixte_certifications_et_ia(
    client, db_session, fake_ai, tmp_path, monkeypatch
):
    _seed_current_job(db_session, skills=["Python"])
    _mock_france_travail(monkeypatch)

    async def _comp_par_code(code):
        if code == "M1405":
            return {
                "code": code,
                "competences": ["Développer en Python", "Deep Learning"],
                "checked_at": "2026-02-01",
                "source_url": "https://francetravail.io/competences",
            }
        return {
            "code": code,
            "competences": ["Gouvernance SI"],
            "checked_at": "2026-02-01",
            "source_url": "https://francetravail.io/competences",
        }

    monkeypatch.setattr(france_travail, "get_competences", _comp_par_code)

    cert_file = tmp_path / "certs.json"
    cert_file.write_text(
        json.dumps(
            [
                {
                    "id": "dl-1",
                    "name": "Deep Learning Specialization",
                    "skills": ["Deep Learning"],
                    "duration_hours": 42,
                    "source_url": "https://example.com/dl",
                    "checked_at": "2026-02-02",
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(trajectories, "CERTIFICATIONS_PATH", cert_file)
    calls = fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "M1806", "months": 4},
                    {"id": "M1810", "months": 5},
                    {"id": "M1402", "months": 7},
                ]
            }
        )
    )

    resp = client.get("/api/trajectories/")
    assert resp.status_code == 200
    assert len(calls) == 1
    assert "M1405" not in calls[0]["prompt"]
    assert "M1805" not in calls[0]["prompt"]

    nodes_by_id = {n["id"]: n for n in resp.json()["nodes"]}
    assert nodes_by_id["M1805"]["estimatedTime"]["note"] == "Poste actuel"
    assert nodes_by_id["M1405"]["estimatedTime"]["estimated"] is False
    assert nodes_by_id["M1405"]["estimatedTime"]["source"] == "Radar certifications (certifications.json)"
    assert nodes_by_id["M1405"]["estimatedTime"]["value"]["hours"] == 42

    assert nodes_by_id["M1806"]["estimatedTime"]["estimated"] is True
    assert nodes_by_id["M1806"]["estimatedTime"]["source"] == "estimation IA"
    assert nodes_by_id["M1806"]["estimatedTime"]["value"] == {"months": 4, "hours": None}


def test_env_example_documente_france_travail():
    env_example = Path(__file__).resolve().parent.parent / ".env.example"
    content = env_example.read_text(encoding="utf-8")
    assert "FRANCE_TRAVAIL_CLIENT_ID=" in content
    assert "FRANCE_TRAVAIL_CLIENT_SECRET=" in content
    for scope in france_travail.SCOPES.values():
        assert scope in content
