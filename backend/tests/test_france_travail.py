import asyncio
from datetime import date
from pathlib import Path

import httpx
import pytest

import app
from app.services.resources import france_travail
from app.services.resources.base import SourceUnavailable


def fake_send(monkeypatch, routes):
    """Remplace france_travail._send par un routeur simulé et journalise les appels."""
    calls = []

    async def _mock_send(method: str, url: str, **kwargs) -> httpx.Response:
        calls.append((method, url, kwargs))
        for fragment, handler in routes.items():
            if fragment in url:
                status, payload = (
                    handler(method, url, kwargs) if callable(handler) else handler
                )
                return httpx.Response(
                    status,
                    json=payload,
                    request=httpx.Request(method, url),
                )
        raise AssertionError(f"URL inattendue dans fake_send : {method} {url}")

    monkeypatch.setattr(france_travail, "_send", _mock_send)
    return calls


def _set_credentials(monkeypatch):
    monkeypatch.setenv("FRANCE_TRAVAIL_CLIENT_ID", "test-id")
    monkeypatch.setenv("FRANCE_TRAVAIL_CLIENT_SECRET", "test-secret")


@pytest.mark.parametrize(
    ("fn", "arg"),
    [
        (france_travail.romeo_predict, "développeur"),
        (france_travail.get_metier, "M1805"),
        (france_travail.get_competences, "M1805"),
        (france_travail.get_market_stats, "M1805"),
        (france_travail.get_access_rate, "M1805"),
    ],
)
def test_sans_credentials_source_indisponible(monkeypatch, fn, arg):
    called = False

    async def _spy_send(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("_send ne doit pas être appelé sans identifiants")

    monkeypatch.setattr(france_travail, "_send", _spy_send)

    with pytest.raises(SourceUnavailable) as exc_info:
        asyncio.run(fn(arg))

    assert exc_info.value.source == "france_travail"
    assert called is False


def test_token_mis_en_cache_par_scope(monkeypatch):
    _set_credentials(monkeypatch)
    calls = fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["romeo"]: (
                200,
                [
                    {
                        "identifiant": "1",
                        "metiersRome": [
                            {
                                "codeRome": "M1805",
                                "libelleRome": "Études et développement informatique",
                                "libelleAppellation": "Développeur",
                                "scorePrediction": 0.91,
                            }
                        ],
                    }
                ],
            ),
            "/rome-metiers/": (
                200,
                {"code": "M1805", "libelle": "Études et développement informatique", "mobilites": []},
            ),
        },
    )

    asyncio.run(france_travail.romeo_predict("développeur python"))
    asyncio.run(france_travail.romeo_predict("ingénieur logiciel"))
    asyncio.run(france_travail.get_metier("M1805"))

    token_calls = [c for c in calls if france_travail.TOKEN_URL in c[1]]
    assert len(token_calls) == 2
    assert token_calls[0][2]["data"]["scope"] == france_travail.SCOPES["romeo"]
    assert token_calls[1][2]["data"]["scope"] == france_travail.SCOPES["metiers"]


def test_romeo_meilleur_score(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["romeo"]: (
                200,
                [
                    {
                        "identifiant": "1",
                        "metiersRome": [
                            {
                                "codeRome": "M1801",
                                "libelleRome": "Autre métier",
                                "libelleAppellation": "Autre",
                                "scorePrediction": 0.4,
                            },
                            {
                                "codeRome": "M1805",
                                "libelleRome": "Études et développement informatique",
                                "libelleAppellation": "Ingénieur logiciel",
                                "scorePrediction": 0.9,
                            },
                        ],
                    }
                ],
            ),
        },
    )

    res = asyncio.run(france_travail.romeo_predict("ingénieur logiciel"))
    assert res is not None
    assert res["code_rome"] == "M1805"
    assert res["score"] == 0.9
    assert res["checked_at"] == date.today().isoformat()
    assert res["source_url"] == france_travail.DOC_URLS["romeo"]

    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["romeo"]: (200, []),
        },
    )
    assert asyncio.run(france_travail.romeo_predict("inconnu")) is None


def test_mobilites_parsees(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            "/rome-metiers/": (
                200,
                {
                    "code": "M1805",
                    "libelle": "Études et développement informatique",
                    "mobilites": [
                        {"metierCible": {"code": "M1806", "libelle": "Conseil et maîtrise d'ouvrage"}},
                        {"metierCible": {"code": "M1805", "libelle": "Doublon courant"}},
                        {},
                    ],
                },
            ),
        },
    )

    res = asyncio.run(france_travail.get_metier("M1805"))
    assert res is not None
    assert res["mobilites"] == [
        {"code": "M1806", "libelle": "Conseil et maîtrise d'ouvrage"}
    ]


def test_competences_collectees(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            "/rome-fiches-metiers/": (
                200,
                {
                    "competencesMobilisees": [
                        {"libelle": "Développer en Python"},
                        {"libelle": "Déployer avec Docker"},
                    ],
                    "bloc": {
                        "savoirs": [
                            {"libelle": "Développer en Python"},
                            {"libelle": "Architecture logicielle"},
                        ],
                        "savoirFaire": [{"libelle": "Tests automatisés"}],
                    },
                },
            ),
        },
    )

    res = asyncio.run(france_travail.get_competences("M1805"))
    assert res is not None
    assert res["competences"] == [
        "Développer en Python",
        "Déployer avec Docker",
        "Architecture logicielle",
        "Tests automatisés",
    ]


def test_scope_refuse_isole(monkeypatch):
    _set_credentials(monkeypatch)

    def _token_handler(method, url, kwargs):
        scope = kwargs["data"]["scope"]
        if scope == france_travail.SCOPES["competences"]:
            return 400, {"error": "invalid_scope"}
        return 200, {"access_token": "tok", "expires_in": 1500}

    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: _token_handler,
            "/rome-metiers/": (
                200,
                {"code": "M1805", "libelle": "Études et dev", "mobilites": []},
            ),
        },
    )

    with pytest.raises(SourceUnavailable) as exc_info:
        asyncio.run(france_travail.get_competences("M1805"))
    assert exc_info.value.source == "france_travail:competences"

    metier = asyncio.run(france_travail.get_metier("M1805"))
    assert metier is not None
    assert metier["code"] == "M1805"


def test_api_403_scope(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            "/stats-offres-demandes-emploi/": (403, {"message": "forbidden"}),
        },
    )

    with pytest.raises(SourceUnavailable) as exc_info:
        asyncio.run(france_travail.get_market_stats("M1805"))
    assert exc_info.value.source == "france_travail:marche"


def test_aucune_table_rome_en_dur():
    assert not hasattr(france_travail, "_TITLE_TO_ROME")
    assert not hasattr(france_travail, "_DEFAULT_ROME")
    assert not hasattr(france_travail, "_CITY_TO_REGION")
    assert not hasattr(france_travail, "_DEFAULT_REGION")
    legacy_path = Path(app.__file__).parent / "services" / "france_travail_service.py"
    assert not legacy_path.exists()


def test_token_renouvele_apres_expiration(monkeypatch):
    _set_credentials(monkeypatch)
    clock = [1000.0]
    monkeypatch.setattr(france_travail.time, "monotonic", lambda: clock[0])

    calls = fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 120}),
            france_travail.PATHS["romeo"]: (200, []),
        },
    )

    asyncio.run(france_travail.romeo_predict("titre A"))
    clock[0] = 1050.0
    asyncio.run(france_travail.romeo_predict("titre B"))
    assert len([c for c in calls if france_travail.TOKEN_URL in c[1]]) == 1

    clock[0] = 1070.0  # > 1000 + 120 - 60
    asyncio.run(france_travail.romeo_predict("titre C"))
    assert len([c for c in calls if france_travail.TOKEN_URL in c[1]]) == 2


def test_cache_ttl_evite_double_appel_api(monkeypatch):
    _set_credentials(monkeypatch)
    calls = fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            "/rome-metiers/": (
                200,
                {"code": "M1805", "libelle": "Études et dev", "mobilites": []},
            ),
        },
    )

    first = asyncio.run(france_travail.get_metier("M1805"))
    second = asyncio.run(france_travail.get_metier("M1805"))
    assert first == second
    assert len([c for c in calls if "/rome-metiers/" in c[1]]) == 1


def test_mobilites_sortantes_et_404(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            "/rome-metiers/v1/metiers/metier/M1805": (
                200,
                {
                    "codeRome": "M1805",
                    "libelleRome": "Études et dev",
                    "mobilitesSortantes": [
                        {"metier": {"codeRome": "M1806", "libelleRome": "Conseil SI"}},
                        {"metier": {"codeRome": "M1806", "libelleRome": "Doublon"}},
                        {"metier": {"codeRome": "M1405", "libelleRome": "Data science"}},
                    ],
                },
            ),
            "/rome-metiers/v1/metiers/metier/Z9999": (404, {"message": "not found"}),
        },
    )

    res = asyncio.run(france_travail.get_metier("M1805"))
    assert res is not None
    assert res["mobilites"] == [
        {"code": "M1806", "libelle": "Conseil SI"},
        {"code": "M1405", "libelle": "Data science"},
    ]
    assert asyncio.run(france_travail.get_metier("Z9999")) is None


def test_market_stats_nominal_partiel_et_inexploitable(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["offres"]: (
                200,
                {"listeValeursParPeriode": [{"codePeriode": "2025T4", "nombreOffres": 1450}]},
            ),
            france_travail.PATHS["tension"]: (
                200,
                {"listeValeursParPeriode": [{"codePeriode": "2025T4", "indicateurTension": "2,75"}]},
            ),
        },
    )
    res = asyncio.run(france_travail.get_market_stats("M1805"))
    assert res["offres"] == 1450
    assert res["tension"] == 2.75
    assert res["periode"] == "2025T4"
    assert res["checked_at"] == date.today().isoformat()
    assert res["source_url"] == france_travail.DOC_URLS["marche"]

    france_travail.clear_caches()
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["offres"]: (403, {"message": "forbidden"}),
            france_travail.PATHS["tension"]: (
                200,
                {"indicateurs": [{"periode": "2025T4", "tension": 3.1}]},
            ),
        },
    )
    partial = asyncio.run(france_travail.get_market_stats("M1805"))
    assert partial["offres"] is None
    assert partial["tension"] == 3.1

    france_travail.clear_caches()
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["offres"]: (200, {"unexpected": "format"}),
            france_travail.PATHS["tension"]: (200, {"unexpected": "format"}),
        },
    )
    unparsed = asyncio.run(france_travail.get_market_stats("M1805"))
    assert unparsed["offres"] is None
    assert unparsed["tension"] is None


def test_access_rate_nominal_et_401(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["acces_emploi"]: (
                200,
                {"listeValeursParPeriode": [{"libellePeriode": "T4 2025", "valeurPrincipaleTaux": 64.2}]},
            ),
        },
    )
    res = asyncio.run(france_travail.get_access_rate("M1805"))
    assert res["taux"] == 64.2
    assert res["periode"] == "T4 2025"
    assert res["checked_at"] == date.today().isoformat()
    assert res["source_url"] == france_travail.DOC_URLS["acces_emploi"]

    france_travail.clear_caches()
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["acces_emploi"]: (401, {"error": "unauthorized"}),
        },
    )
    with pytest.raises(SourceUnavailable) as exc_info:
        asyncio.run(france_travail.get_access_rate("M1805"))
    assert exc_info.value.source == "france_travail:acces_emploi"


def test_rate_limit_429_et_timeout_reseau(monkeypatch):
    _set_credentials(monkeypatch)
    fake_send(
        monkeypatch,
        {
            france_travail.TOKEN_URL: (200, {"access_token": "tok", "expires_in": 1500}),
            france_travail.PATHS["romeo"]: (429, {"message": "too many requests"}),
        },
    )
    with pytest.raises(SourceUnavailable) as exc_info:
        asyncio.run(france_travail.romeo_predict("dev"))
    assert exc_info.value.source == "france_travail:romeo"

    class _TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def request(self, method, url, **kwargs):
            raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(france_travail.httpx, "AsyncClient", _TimeoutClient)
    with pytest.raises(SourceUnavailable) as net_exc:
        asyncio.run(france_travail._send("GET", "https://api.francetravail.io/test"))
    assert net_exc.value.source == "france_travail"
