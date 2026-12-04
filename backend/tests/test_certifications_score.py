import asyncio
import json
import math
from types import SimpleNamespace

import pytest

from app.schemas import Certification
from app.services import ai_service
from app.services.resources import adzuna
from app.services.resources.certifications import (
    compute_impact_score,
    cost_component,
    demand_component,
    filter_catalog,
    fit_component,
    load_catalog,
    salary_component,
    terms_match,
)


@pytest.mark.parametrize(
    "a, b, expected",
    [
        ("Python", "python", True),
        ("MLOps", "mlops", True),
        ("Kubernetes", "kubernetes (cka)", True),
        ("machine learning engineer", "ml engineer", False),
        ("Ingénieur IA", "ingénieur ia", True),
        ("Lead Ingénieur IA senior", "ingénieur ia", True),
        ("R", "pytorch", False),
        ("Go", "google cloud", False),
        ("C", "ci/cd", False),
        ("C++", "c++", True),
        ("", "python", False),
    ],
)
def test_terms_match_uses_whole_words(a, b, expected):
    assert terms_match(a, b) is expected


def test_fit_component_short_skill_names_do_not_match_by_substring():
    cert = _sample_cert(skills=["pytorch", "google cloud", "ci/cd"], roles=["ml engineer"])
    skills = [
        SimpleNamespace(name="R", level=1, target_level=3),
        SimpleNamespace(name="Go", level=1, target_level=3),
        SimpleNamespace(name="C", level=1, target_level=3),
    ]
    comp = fit_component(cert, skills=skills, objectives=[], now_iso="2026-12-04T10:00:00+00:00")
    assert comp.value == 0
    assert "aucun écart comblé" in comp.explanation


def _sample_cert(**overrides) -> Certification:
    data = {
        "id": "sample-cert",
        "name": "Sample ML Cert",
        "publisher": "AWS",
        "type": "certification",
        "cost": 150,
        "currency": "USD",
        "duration_hours": None,
        "level": "intermediaire",
        "skills": ["mlops", "python"],
        "roles": ["machine learning engineer", "mlops"],
        "cpf_eligible": False,
        "url": "https://example.com/cert",
        "source_url": "https://example.com/cert",
        "checked_at": "2026-11-29",
        "search_query": "Sample ML",
        "notes": None,
    }
    data.update(overrides)
    return Certification(**data)


def test_catalog_loads_and_has_valid_entries():
    catalog = load_catalog()
    assert 25 <= len(catalog) <= 40
    ids = [c.id for c in catalog]
    assert len(ids) == len(set(ids))
    for cert in catalog:
        assert cert.url
        assert cert.source_url
        assert cert.checked_at
        assert cert.search_query
        assert all(skill == skill.lower() for skill in cert.skills)
        assert all(role == role.lower() for role in cert.roles)


def test_filter_catalog_by_all_criteria():
    catalog = load_catalog()

    aws = filter_catalog(catalog, publisher="aws")
    assert len(aws) > 0
    assert all("aws" in c.publisher.lower() for c in aws)

    formations = filter_catalog(catalog, type_="formation")
    assert len(formations) > 0
    assert all(c.type == "formation" for c in formations)

    budget = filter_catalog(catalog, max_cost=100)
    assert len(budget) > 0
    assert all(c.cost is not None and c.cost <= 100 for c in budget)

    cpf_only = filter_catalog(catalog, cpf=True)
    assert len(cpf_only) > 0
    assert all(c.cpf_eligible is True for c in cpf_only)

    advanced = filter_catalog(catalog, level="avance")
    assert len(advanced) > 0
    assert all(c.level == "avance" for c in advanced)


def test_compute_impact_score_with_adzuna():
    cert = _sample_cert()
    adzuna_stats = [
        {
            "country": "fr",
            "count": 120,
            "avg_salary": 60000,
            "salary_sample_size": 5,
            "currency": "EUR",
            "source_url": "https://www.adzuna.fr/search?q=Sample+ML",
            "checked_at": "2026-11-29T10:00:00+00:00",
        },
        {
            "country": "gb",
            "count": 30,
            "avg_salary": None,
            "salary_sample_size": 1,
            "currency": "GBP",
            "source_url": "https://www.adzuna.co.uk/search?q=Sample+ML",
            "checked_at": "2026-11-29T10:00:00+00:00",
        },
    ]

    impact = compute_impact_score(
        cert,
        adzuna_stats=adzuna_stats,
        role_avg_by_country={"fr": 50000},
        ai_estimate=None,
        skills=[SimpleNamespace(name="MLOps", level=2, target_level=4)],
        objectives=[SimpleNamespace(title="Machine Learning Engineer")],
        target_role="machine learning engineer",
        now_iso="2026-11-29T10:00:00+00:00",
    )

    assert len(impact.components) == 4
    assert sum(c.weight for c in impact.components) == pytest.approx(1.0)
    by_key = {c.key: c for c in impact.components}
    assert by_key["demand"].source == "Adzuna"
    assert by_key["demand"].estimated is False
    assert by_key["salary"].available is True
    assert by_key["salary"].value == 100
    assert impact.coverage == pytest.approx(1.0)
    assert impact.total is not None


def test_compute_impact_score_without_adzuna_with_ai_estimate():
    cert = _sample_cert()
    impact = compute_impact_score(
        cert,
        adzuna_stats=None,
        role_avg_by_country={},
        ai_estimate={
            "score": 70,
            "rationale": "Forte demande en cloud ML",
            "model": "claude · claude-sonnet-4-6",
            "checked_at": "2026-11-29T10:00:00+00:00",
        },
        skills=[SimpleNamespace(name="MLOps", level=2, target_level=4)],
        objectives=[SimpleNamespace(title="Machine Learning Engineer")],
        target_role="machine learning engineer",
        now_iso="2026-11-29T10:00:00+00:00",
    )

    by_key = {c.key: c for c in impact.components}
    assert by_key["demand"].estimated is True
    assert by_key["demand"].value == 70
    assert by_key["demand"].explanation.startswith("Estimation IA")
    assert by_key["salary"].available is False
    assert by_key["salary"].value is None
    assert impact.coverage < 1.0

    # demand=70 (0.35), fit=65 (0.25), cost=92 (0.15)
    expected = round((70 * 0.35 + 65 * 0.25 + 92 * 0.15) / (0.35 + 0.25 + 0.15))
    assert impact.total == expected


def test_compute_impact_score_without_market_components():
    cert = _sample_cert(cost=0, cpf_eligible=True)
    impact = compute_impact_score(
        cert,
        adzuna_stats=None,
        role_avg_by_country={},
        ai_estimate=None,
        skills=[SimpleNamespace(name="MLOps", level=2, target_level=4)],
        objectives=[SimpleNamespace(title="Machine Learning Engineer")],
        target_role="machine learning engineer",
        now_iso="2026-11-29T10:00:00+00:00",
    )

    by_key = {c.key: c for c in impact.components}
    assert by_key["demand"].available is False
    assert by_key["salary"].available is False
    assert impact.coverage == pytest.approx(0.40)
    # fit=65 (0.25), cost=100 (0.15)
    assert impact.total == round((65 * 0.25 + 100 * 0.15) / 0.40)


def test_fit_component_gaps_and_empty_profile():
    cert = _sample_cert()
    comp = fit_component(
        cert,
        skills=[SimpleNamespace(name="MLOps", level=2, target_level=4)],
        objectives=[SimpleNamespace(title="Machine Learning Engineer")],
        now_iso="2026-11-29T10:00:00+00:00",
    )
    assert comp.available is True
    assert comp.value == 65  # 70 * 0.5 + 30

    empty_comp = fit_component(cert, skills=[], objectives=[], now_iso="2026-11-29T10:00:00+00:00")
    assert empty_comp.available is False
    assert empty_comp.value is None


def test_cost_component_free_cpf_and_missing():
    free_cpf = cost_component(_sample_cert(cost=0, duration_hours=None, cpf_eligible=True))
    assert free_cpf.available is True
    assert free_cpf.value == 100
    assert "Gratuit" in free_cpf.explanation
    assert "éligible CPF" in free_cpf.explanation

    missing = cost_component(_sample_cert(cost=None, duration_hours=None))
    assert missing.available is False
    assert missing.value is None


def test_cost_component_combines_cost_and_duration_and_clamps():
    both = cost_component(_sample_cert(cost=200, duration_hours=40, cpf_eligible=False))
    assert both.available is True
    assert both.value == 90
    assert "200 USD" in both.explanation
    assert "40 h" in both.explanation
    assert "hors CPF" in both.explanation

    hours_only_cpf = cost_component(_sample_cert(cost=None, duration_hours=40, cpf_eligible=True))
    assert hours_only_cpf.available is True
    assert hours_only_cpf.value == 100
    assert "coût non renseigné" in hours_only_cpf.explanation

    expensive = cost_component(_sample_cert(cost=5000, duration_hours=500, cpf_eligible=False))
    assert expensive.available is True
    assert expensive.value == 0


def test_salary_component_multi_country_and_unavailable_cases():
    stats = [
        {
            "country": "fr",
            "avg_salary": 55000,
            "currency": "EUR",
            "source_url": "https://www.adzuna.fr/search?q=ML",
            "checked_at": "2026-11-29T10:00:00+00:00",
        },
        {
            "country": "gb",
            "avg_salary": 66000,
            "currency": "GBP",
            "source_url": "https://www.adzuna.co.uk/search?q=ML",
            "checked_at": "2026-11-29T11:00:00+00:00",
        },
    ]
    comp = salary_component(stats, {"fr": 50000, "gb": 60000}, "machine learning engineer")
    assert comp.available is True
    assert comp.value == 75
    assert comp.source == "Adzuna"
    assert comp.checked_at == "2026-11-29T11:00:00+00:00"
    assert "+10.0 %" in comp.explanation

    below = salary_component(
        [{"country": "fr", "avg_salary": 35000, "currency": "EUR", "checked_at": "2026-11-29T10:00:00+00:00"}],
        {"fr": 50000},
        "machine learning engineer",
    )
    assert below.available is True
    assert below.value == 0

    unpaired = salary_component(stats, {}, "machine learning engineer")
    assert unpaired.available is False
    assert unpaired.value is None


def test_demand_component_adzuna_ai_and_unavailable():
    adzuna_comp = demand_component(
        [
            {
                "country": "fr",
                "count": 120,
                "source_url": "https://www.adzuna.fr/search?q=Sample+ML",
                "checked_at": "2026-11-29T10:00:00+00:00",
            },
            {
                "country": "gb",
                "count": 30,
                "source_url": "https://www.adzuna.co.uk/search?q=Sample+ML",
                "checked_at": "2026-11-29T12:00:00+00:00",
            },
        ],
        None,
        "Sample ML",
    )
    expected_val = round(100 * math.log10(1 + 150) / math.log10(1 + 500))
    assert adzuna_comp.available is True
    assert adzuna_comp.estimated is False
    assert adzuna_comp.value == expected_val
    assert adzuna_comp.source == "Adzuna"
    assert adzuna_comp.source_url == "https://www.adzuna.fr/search?q=Sample+ML"
    assert adzuna_comp.checked_at == "2026-11-29T12:00:00+00:00"

    unavail = demand_component(None, None, "Sample ML")
    assert unavail.available is False
    assert unavail.value is None
    assert unavail.source == "—"


def test_fit_component_ignores_met_targets_and_saturates_at_two_gaps():
    cert = _sample_cert(skills=["mlops", "python", "kubernetes"], roles=["ml engineer"])
    skills = [
        SimpleNamespace(name="MLOps", level=2, target_level=4),
        SimpleNamespace(name="Python", level=3, target_level=5),
        SimpleNamespace(name="Kubernetes", level=1, target_level=3),
        SimpleNamespace(name="Docker", level=4, target_level=4),
        SimpleNamespace(name="SQL", level=1, target_level=None),
    ]
    comp = fit_component(cert, skills=skills, objectives=[], now_iso="2026-11-29T10:00:00+00:00")
    assert comp.available is True
    assert comp.value == 70
    assert "aucun objectif concerné" in comp.explanation

    no_match = fit_component(
        cert,
        skills=[SimpleNamespace(name="Docker", level=4, target_level=4)],
        objectives=[SimpleNamespace(title="Product Manager")],
        now_iso="2026-11-29T10:00:00+00:00",
    )
    assert no_match.available is True
    assert no_match.value == 0


def test_compute_impact_score_all_unavailable_returns_none_total():
    impact = compute_impact_score(
        _sample_cert(cost=None, duration_hours=None),
        adzuna_stats=None,
        role_avg_by_country={},
        ai_estimate=None,
        skills=[],
        objectives=[],
        target_role="machine learning engineer",
        now_iso="2026-11-29T10:00:00+00:00",
    )
    assert impact.total is None
    assert impact.coverage == 0.0
    assert all(c.available is False and c.value is None for c in impact.components)


def test_estimate_certification_demand_filters_unknown_and_clamps_scores(fake_ai):
    assert asyncio.run(ai_service.estimate_certification_demand([], "machine learning engineer")) == {}

    fake_ai(
        json.dumps(
            {
                "estimates": [
                    {"id": "c1", "score": 140, "rationale": " Très demandée "},
                    {"id": "c2", "score": -10, "rationale": "Niche"},
                    {"id": "unknown", "score": 80, "rationale": "Ignorée"},
                    {"id": "c3", "score": True, "rationale": "Bool invalide"},
                    {"id": "c4", "score": "bad", "rationale": "String invalide"},
                ]
            }
        )
    )
    certs = [
        {"id": "c1", "name": "Cert 1", "publisher": "Pub"},
        {"id": "c2", "name": "Cert 2", "publisher": "Pub"},
        {"id": "c3", "name": "Cert 3", "publisher": "Pub"},
        {"id": "c4", "name": "Cert 4", "publisher": "Pub"},
    ]

    result = asyncio.run(ai_service.estimate_certification_demand(certs, "machine learning engineer"))
    assert result == {
        "c1": {"score": 100, "rationale": "Très demandée"},
        "c2": {"score": 0, "rationale": "Niche"},
    }


def test_adzuna_get_certification_stats_uses_phrase_and_salary_threshold(monkeypatch):
    captured = []

    async def fake_search(query, country_code, city, per_page, *, phrase=False):
        captured.append((query, country_code, city, per_page, phrase))
        if query == "Sparse Cert":
            return {
                "count": 18,
                "results": [
                    {"salary_min": 50000, "salary_max": 60000},
                    {"salary_min": 55000, "salary_max": 65000},
                    {"salary_min": 500, "salary_max": 700},
                    {"salary_min": 60000, "salary_max": None},
                ],
            }
        return {
            "count": 42,
            "results": [
                {"salary_min": 50000, "salary_max": 60000},
                {"salary_min": 60000, "salary_max": 70000},
                {"salary_min": 70000, "salary_max": 80000},
            ],
        }

    monkeypatch.setattr(adzuna, "_search", fake_search)

    sparse = asyncio.run(adzuna.get_certification_stats("Sparse Cert", "fr"))
    assert sparse["count"] == 18
    assert sparse["avg_salary"] is None
    assert sparse["salary_sample_size"] == 2
    assert captured[0] == ("Sparse Cert", "fr", None, 50, True)

    rich = asyncio.run(adzuna.get_certification_stats("AWS ML", "fr"))
    assert rich["count"] == 42
    assert rich["avg_salary"] == 65000
    assert rich["salary_sample_size"] == 3
    assert rich["currency"] == "EUR"
    assert rich["source_url"] == "https://www.adzuna.fr/search?q=AWS+ML"
    assert rich["checked_at"]
