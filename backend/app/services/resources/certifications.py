import asyncio
import json
import logging
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from app.schemas import (
    Certification,
    CertificationProgressResponse,
    CertificationResponse,
    ImpactScore,
    ScoreComponent,
)
from app.services import ai_service
from app.services.resources import adzuna
from app.services.resources.cache import ttl_cache

logger = logging.getLogger("career_path.resources.certifications")

CATALOG_PATH = Path(__file__).resolve().parents[2] / "data" / "certifications.json"
MARKET_COUNTRIES = ["fr", "gb"]
DEFAULT_TARGET_ROLE = "machine learning engineer"
WEIGHTS = {"demand": 0.35, "salary": 0.25, "fit": 0.25, "cost": 0.15}
LABELS = {
    "demand": "Demande marché",
    "salary": "Prime salariale",
    "fit": "Adéquation profil",
    "cost": "Coût / effort",
}
DEMAND_SATURATION = 500  # offres cumulées → 100/100


def _clamp(v: float) -> int:
    return max(0, min(100, round(v)))


def load_catalog() -> List[Certification]:
    raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return [Certification.model_validate(entry) for entry in raw]


def filter_catalog(
    certs: Iterable[Certification],
    *,
    publisher: Optional[str] = None,
    type_: Optional[str] = None,
    max_cost: Optional[float] = None,
    cpf: Optional[bool] = None,
    level: Optional[str] = None,
) -> List[Certification]:
    pub_q = publisher.strip().lower() if publisher else None
    result: List[Certification] = []
    for cert in certs:
        if pub_q and pub_q not in cert.publisher.lower():
            continue
        if type_ and cert.type != type_:
            continue
        if max_cost is not None and (cert.cost is None or cert.cost > max_cost):
            continue
        if cpf is not None and cert.cpf_eligible != cpf:
            continue
        if level and cert.level != level:
            continue
        result.append(cert)
    return result


def demand_component(
    adzuna_stats: Optional[List[dict]],
    ai_estimate: Optional[dict],
    search_query: str,
) -> ScoreComponent:
    weight = WEIGHTS["demand"]
    label = LABELS["demand"]

    if adzuna_stats:
        total = sum(int(s.get("count") or 0) for s in adzuna_stats)
        value = _clamp(100 * math.log10(1 + total) / math.log10(1 + DEMAND_SATURATION))
        parts = []
        for idx, stat in enumerate(adzuna_stats):
            count = int(stat.get("count") or 0)
            country = str(stat.get("country") or "").upper()
            if idx == 0:
                noun = "offre" if count == 1 else "offres"
                parts.append(f"{count} {noun} en {country}")
            else:
                parts.append(f"{count} en {country}")
        explanation = f"{', '.join(parts)} citent « {search_query} »"
        checked_at = max((s.get("checked_at") for s in adzuna_stats if s.get("checked_at")), default=None)
        return ScoreComponent(
            key="demand",
            label=label,
            value=value,
            weight=weight,
            available=True,
            estimated=False,
            explanation=explanation,
            source="Adzuna",
            source_url=adzuna_stats[0].get("source_url"),
            checked_at=checked_at,
        )

    if ai_estimate is not None:
        value = _clamp(float(ai_estimate["score"]))
        rationale = str(ai_estimate.get("rationale") or "").strip()
        explanation = f"Estimation IA : {rationale}" if rationale else "Estimation IA : demande relative estimée"
        model = ai_estimate.get("model") or "IA"
        return ScoreComponent(
            key="demand",
            label=label,
            value=value,
            weight=weight,
            available=True,
            estimated=True,
            explanation=explanation,
            source=f"Estimation IA ({model})",
            source_url=None,
            checked_at=ai_estimate.get("checked_at"),
        )

    return ScoreComponent(
        key="demand",
        label=label,
        value=None,
        weight=weight,
        available=False,
        estimated=False,
        explanation="Non disponible : Adzuna non configuré et estimation IA indisponible",
        source="—",
        source_url=None,
        checked_at=None,
    )


def salary_component(
    adzuna_stats: Optional[List[dict]],
    role_avg_by_country: Dict[str, int],
    target_role: str,
) -> ScoreComponent:
    weight = WEIGHTS["salary"]
    label = LABELS["salary"]

    paired = [
        s for s in (adzuna_stats or [])
        if s.get("avg_salary") and role_avg_by_country.get(s.get("country"))
    ]
    if not paired:
        first_url = adzuna_stats[0].get("source_url") if adzuna_stats else None
        checked_at = max(
            (s.get("checked_at") for s in (adzuna_stats or []) if s.get("checked_at")),
            default=None,
        )
        return ScoreComponent(
            key="salary",
            label=label,
            value=None,
            weight=weight,
            available=False,
            estimated=False,
            explanation="Non disponible : pas assez d'offres avec salaire (Adzuna)",
            source="Adzuna",
            source_url=first_url,
            checked_at=checked_at,
        )

    ratios = [s["avg_salary"] / role_avg_by_country[s["country"]] for s in paired]
    pct = (sum(ratios) / len(ratios) - 1) * 100
    value = _clamp(50 + 2.5 * pct)
    country_details = ", ".join(
        f"{s['country'].upper()} : {s['avg_salary']} vs {role_avg_by_country[s['country']]} {s.get('currency', '')}".strip()
        for s in paired
    )
    explanation = f"{country_details} ({pct:+.1f} % vs « {target_role} »)"
    checked_at = max((s.get("checked_at") for s in paired if s.get("checked_at")), default=None)
    return ScoreComponent(
        key="salary",
        label=label,
        value=value,
        weight=weight,
        available=True,
        estimated=False,
        explanation=explanation,
        source="Adzuna",
        source_url=paired[0].get("source_url"),
        checked_at=checked_at,
    )


def _contains_term(haystack: str, term: str) -> bool:
    # Mot (ou groupe de mots) entier : « r » ne matche pas « pytorch », « c++ » reste échappé
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", haystack) is not None


def terms_match(a: str, b: str) -> bool:
    """Vrai si l'un des deux libellés contient l'autre en mots entiers (insensible à la casse)."""
    a, b = a.strip().lower(), b.strip().lower()
    if not a or not b:
        return False
    return _contains_term(a, b) or _contains_term(b, a)


def fit_component(
    cert: Certification,
    skills: List,
    objectives: List,
    now_iso: str,
) -> ScoreComponent:
    weight = WEIGHTS["fit"]
    label = LABELS["fit"]
    gaps = [s for s in skills if getattr(s, "target_level", None) and s.level < s.target_level]

    if not gaps and not objectives:
        return ScoreComponent(
            key="fit",
            label=label,
            value=None,
            weight=weight,
            available=False,
            estimated=False,
            explanation="Non disponible : renseignez des niveaux cibles (Compétences) ou des objectifs",
            source="Vos compétences et objectifs",
            source_url=None,
            checked_at=now_iso,
        )

    closed = [s for s in gaps if any(terms_match(s.name, cs) for cs in cert.skills)]
    matched = [o for o in objectives if any(terms_match(o.title, r) for r in cert.roles)]

    value = _clamp(70 * min(1, len(closed) / 2) + (30 if matched else 0))
    gaps_txt = ", ".join(s.name for s in closed) if closed else "aucun écart comblé"
    objs_txt = ", ".join(o.title for o in matched) if matched else "aucun objectif concerné"
    explanation = f"Écarts comblés : {gaps_txt} · Objectifs : {objs_txt}"

    return ScoreComponent(
        key="fit",
        label=label,
        value=value,
        weight=weight,
        available=True,
        estimated=False,
        explanation=explanation,
        source="Vos compétences et objectifs",
        source_url=None,
        checked_at=now_iso,
    )


def cost_component(cert: Certification) -> ScoreComponent:
    weight = WEIGHTS["cost"]
    label = LABELS["cost"]
    source = f"Page officielle {cert.publisher}"

    parts: List[Tuple[float, float]] = []
    if cert.cost is not None:
        cost_score = max(0.0, min(100.0, 100.0 - cert.cost / 20.0))
        parts.append((cost_score, 0.6))
    if cert.duration_hours is not None:
        hours_score = max(0.0, min(100.0, 100.0 - cert.duration_hours / 4.0))
        parts.append((hours_score, 0.4))

    if not parts:
        return ScoreComponent(
            key="cost",
            label=label,
            value=None,
            weight=weight,
            available=False,
            estimated=False,
            explanation="Non disponible : coût et durée non renseignés",
            source=source,
            source_url=cert.source_url,
            checked_at=cert.checked_at,
        )

    total_w = sum(w for _, w in parts)
    mix = sum(score * w for score, w in parts) / total_w
    value = _clamp(mix + (10 if cert.cpf_eligible else 0))

    if cert.cost == 0:
        cost_str = "Gratuit"
    elif cert.cost is not None:
        amt = int(cert.cost) if float(cert.cost).is_integer() else cert.cost
        cost_str = f"{amt} {cert.currency}"
    else:
        cost_str = "coût non renseigné"

    if cert.duration_hours is not None:
        hrs = int(cert.duration_hours) if float(cert.duration_hours).is_integer() else cert.duration_hours
        hours_str = f"{hrs} h"
    else:
        hours_str = "durée non renseignée"

    cpf_str = "éligible CPF" if cert.cpf_eligible else "hors CPF"
    explanation = f"{cost_str}, {hours_str}, {cpf_str} (devise non convertie)"

    return ScoreComponent(
        key="cost",
        label=label,
        value=value,
        weight=weight,
        available=True,
        estimated=False,
        explanation=explanation,
        source=source,
        source_url=cert.source_url,
        checked_at=cert.checked_at,
    )


def compute_impact_score(
    cert: Certification,
    *,
    adzuna_stats: Optional[List[dict]],
    role_avg_by_country: Dict[str, int],
    ai_estimate: Optional[dict],
    skills: List,
    objectives: List,
    target_role: str,
    now_iso: str,
) -> ImpactScore:
    components = [
        demand_component(adzuna_stats, ai_estimate, cert.search_query),
        salary_component(adzuna_stats, role_avg_by_country, target_role),
        fit_component(cert, skills, objectives, now_iso),
        cost_component(cert),
    ]
    avail = [c for c in components if c.available and c.value is not None]
    coverage = round(sum(c.weight for c in avail), 2)
    if avail:
        total_weight = sum(c.weight for c in avail)
        total = round(sum(c.value * c.weight for c in avail) / total_weight)
    else:
        total = None
    return ImpactScore(total=total, coverage=coverage, components=components)


@ttl_cache(ttl_seconds=86400)
async def _ai_demand_estimates(cert_ids: Tuple[str, ...], target_role: str) -> Dict[str, dict]:
    if not cert_ids:
        return {}
    by_id = {c.id: c for c in load_catalog()}
    payload = [
        {"id": cid, "name": by_id[cid].name, "publisher": by_id[cid].publisher}
        for cid in cert_ids
        if cid in by_id
    ]
    if not payload:
        return {}
    raw_estimates = await ai_service.estimate_certification_demand(payload, target_role)
    info = ai_service.get_ai_info()
    model_label = f"{info['provider']} · {info['model']}"
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {
        cid: {
            "score": est["score"],
            "rationale": est["rationale"],
            "model": model_label,
            "checked_at": checked_at,
        }
        for cid, est in raw_estimates.items()
    }


async def _safe_cert_stats(sem: asyncio.Semaphore, query: str, country_code: str) -> Optional[dict]:
    async with sem:
        try:
            return await adzuna.get_certification_stats(query, country_code)
        except Exception as exc:
            logger.warning(f"Adzuna cert stats échoué ({query}, {country_code}) : {exc}")
            return None


async def _safe_role_salary(sem: asyncio.Semaphore, role: str, country_code: str) -> Optional[dict]:
    async with sem:
        try:
            return await adzuna.get_salary_stats(role, country_code)
        except Exception as exc:
            logger.warning(f"Adzuna role salary échoué ({role}, {country_code}) : {exc}")
            return None


async def score_certifications(
    certs: List[Certification],
    skills: List,
    objectives: List,
    progress_by_id: Dict[str, CertificationProgressResponse],
    target_role: Optional[str] = None,
) -> List[CertificationResponse]:
    visible_objs = [o for o in objectives if getattr(o, "is_visible", True)]
    role = target_role or (visible_objs[0].title if visible_objs else DEFAULT_TARGET_ROLE)
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    stats_by_id: Dict[str, List[dict]] = {}
    role_avg_by_country: Dict[str, int] = {}
    ai_estimates: Dict[str, dict] = {}

    if certs:
        if adzuna.is_configured():
            sem = asyncio.Semaphore(4)
            cert_pairs = [(c.id, c.search_query, code) for c in certs for code in MARKET_COUNTRIES]
            cert_results, role_results = await asyncio.gather(
                asyncio.gather(*[_safe_cert_stats(sem, q, code) for _, q, code in cert_pairs]),
                asyncio.gather(*[_safe_role_salary(sem, role, code) for code in MARKET_COUNTRIES]),
            )
            for (cid, _, _), stat in zip(cert_pairs, cert_results):
                if stat is not None:
                    stats_by_id.setdefault(cid, []).append(stat)
            for code, stat in zip(MARKET_COUNTRIES, role_results):
                if stat and stat.get("avg"):
                    role_avg_by_country[code] = int(stat["avg"])
        else:
            # Toujours estimer le catalogue complet (un seul appel IA, mis en cache 24 h) puis
            # filtrer : l'IA note les certifs les unes par rapport aux autres, donc un lot
            # partiel donnerait un score différent selon les filtres ou la vue détail.
            try:
                all_ids = tuple(c.id for c in load_catalog())
                ai_estimates = await _ai_demand_estimates(all_ids, role)
            except Exception as exc:
                logger.warning(f"Estimation IA certifications indisponible : {exc}")
                ai_estimates = {}

    scored: List[CertificationResponse] = []
    for cert in certs:
        impact = compute_impact_score(
            cert,
            adzuna_stats=stats_by_id.get(cert.id) or None,
            role_avg_by_country=role_avg_by_country,
            ai_estimate=ai_estimates.get(cert.id),
            skills=skills,
            objectives=objectives,
            target_role=role,
            now_iso=now_iso,
        )
        scored.append(
            CertificationResponse(
                **cert.model_dump(),
                impact=impact,
                progress=progress_by_id.get(cert.id),
            )
        )

    scored.sort(key=lambda r: (r.impact.total is None, -(r.impact.total or 0), r.name))
    return scored
