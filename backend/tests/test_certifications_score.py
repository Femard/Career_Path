from types import SimpleNamespace

import pytest

from app.schemas import Certification
from app.services.resources.certifications import (
    compute_impact_score,
    cost_component,
    fit_component,
    load_catalog,
)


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

    missing = cost_component(_sample_cert(cost=None, duration_hours=None))
    assert missing.available is False
    assert missing.value is None
