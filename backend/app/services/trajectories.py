import asyncio
import json
import logging
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any, List, Literal, Optional

from sqlalchemy.orm import Session

from app.models import CareerEventModel, SkillModel
from app.schemas import CamelModel
from app.services import ai_service
from app.services.resources import adzuna, france_travail
from app.services.resources.base import SourceStatus, SourceUnavailable
from app.services.resources.cache import ttl_cache

logger = logging.getLogger("career_path.trajectories")

CERTIFICATIONS_PATH = Path(__file__).resolve().parent.parent / "data" / "certifications.json"
AI_TARGETS = ["ML engineer", "MLOps engineer", "data scientist", "ingénieur IA"]
MAX_HOP1 = 6
MAX_HOP2_PER_PARENT = 2
AI_SOURCE = "estimation IA"
_ENRICH_CONCURRENCY = 4


class SourcedValue(CamelModel):
    value: Any = None
    source: Optional[str] = None
    source_url: Optional[str] = None
    checked_at: Optional[str] = None
    estimated: bool = False
    note: Optional[str] = None


class TrajectoryNode(CamelModel):
    id: str
    label: str
    rome_code: Optional[str] = None
    kind: Literal["current", "mobility", "ai_target"]
    hops: Optional[int] = None
    parent_id: Optional[str] = None
    ai_target_titles: List[str] = []
    rome_match: SourcedValue
    competences: SourcedValue
    estimated_time: SourcedValue
    salary: SourcedValue
    tension: SourcedValue
    offers: SourcedValue
    access_rate: SourcedValue


class TrajectoriesResponse(CamelModel):
    current_title: Optional[str] = None
    nodes: List[TrajectoryNode] = []
    unavailable_sources: List[SourceStatus] = []
    message: Optional[str] = None
    generated_at: str


def _sourced(
    value: Any,
    source: str,
    source_url: Optional[str] = None,
    checked_at: Optional[str] = None,
    estimated: bool = False,
    note: Optional[str] = None,
) -> SourcedValue:
    return SourcedValue(
        value=value,
        source=source,
        source_url=source_url,
        checked_at=checked_at,
        estimated=estimated,
        note=note,
    )


def _unavailable(note: str) -> SourcedValue:
    return SourcedValue(value=None, note=note)


def normalize(text: str) -> str:
    """Normalise un libellé de compétence (accents, casse, ponctuation)."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9+#]+", " ", stripped.lower()).strip()


def _contains(haystack_norm: str, needle_norm: str) -> bool:
    if not needle_norm or not haystack_norm:
        return False
    if len(needle_norm) < 2:
        return haystack_norm == needle_norm
    return bool(re.search(rf"(^| ){re.escape(needle_norm)}( |$)", haystack_norm))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalize(text)).strip("-") or "cible"


def match_skills(
    rome_competences: List[str], user_skills: List[str]
) -> tuple[List[str], List[str]]:
    """Compare les compétences ROME aux compétences de l'utilisateur après normalisation."""
    user_norms = [normalize(s) for s in user_skills if normalize(s)]
    common: List[str] = []
    missing: List[str] = []
    for comp in rome_competences:
        comp_norm = normalize(comp)
        is_common = bool(comp_norm) and any(
            _contains(comp_norm, u_norm) or _contains(u_norm, comp_norm)
            for u_norm in user_norms
        )
        if is_common:
            common.append(comp)
        else:
            missing.append(comp)
    return common, missing


def pick_current_event(events: List[CareerEventModel]) -> Optional[CareerEventModel]:
    """Sélectionne le poste actuel (dernier work is_current, sinon le plus récent)."""
    work_events = [e for e in events if getattr(e, "type", None) == "work"]
    if not work_events:
        return None
    current = [e for e in work_events if getattr(e, "is_current", False)]
    if current:
        return max(current, key=lambda e: e.start_year)
    return max(work_events, key=lambda e: (e.end_year or e.start_year, e.start_year))


def estimate_time_from_certifications(
    missing: List[str], path: Optional[Path] = None
) -> Optional[dict]:
    """Additionne les durées des certifications couvrant les compétences manquantes.

    Lit directement le JSON pour rester découplé du module certifications.
    """
    if not missing:
        return None
    target_path = path or CERTIFICATIONS_PATH
    if not target_path.exists():
        return None
    try:
        data = json.loads(target_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, list):
        return None

    missing_norms = [
        (idx, normalize(skill)) for idx, skill in enumerate(missing) if normalize(skill)
    ]
    if not missing_norms:
        return None

    candidates = []
    for cert in data:
        if not isinstance(cert, dict):
            continue
        cert_skills = [
            normalize(s)
            for s in (cert.get("skills") or [])
            if isinstance(s, str) and normalize(s)
        ]
        if not cert_skills:
            continue
        covered = {
            idx
            for idx, m_norm in missing_norms
            if any(
                _contains(m_norm, c_norm) or _contains(c_norm, m_norm)
                for c_norm in cert_skills
            )
        }
        if covered:
            candidates.append((cert, covered))

    if not candidates:
        return None

    uncovered = {idx for idx, _ in missing_norms}
    chosen: List[dict] = []
    remaining = list(candidates)
    while uncovered and remaining:
        best_idx = -1
        best_gain = 0
        for idx, (_, covered) in enumerate(remaining):
            gain = len(covered & uncovered)
            if gain > best_gain:
                best_gain = gain
                best_idx = idx
        if best_idx < 0 or best_gain == 0:
            break
        cert, covered = remaining.pop(best_idx)
        chosen.append(cert)
        uncovered -= covered

    if not chosen:
        return None

    total_hours = 0.0
    for cert in chosen:
        dur = cert.get("duration_hours")
        if isinstance(dur, bool) or not isinstance(dur, (int, float)):
            return None
        total_hours += float(dur)

    hours_val: Any = int(total_hours) if total_hours.is_integer() else round(total_hours, 1)
    checked_dates = [
        c["checked_at"]
        for c in chosen
        if isinstance(c.get("checked_at"), str) and c["checked_at"]
    ]
    source_url = next((c.get("source_url") for c in chosen if c.get("source_url")), None)
    covered_count = len(missing_norms) - len(uncovered)

    return {
        "hours": hours_val,
        "certifications": [c.get("name") or c.get("id") or "Certification" for c in chosen],
        "covered": covered_count,
        "total": len(missing),
        "source_url": source_url,
        "checked_at": min(checked_dates) if checked_dates else None,
    }


@ttl_cache(86400)
async def _salary(role: str) -> Optional[dict]:
    stats = await adzuna.get_salary_stats(role, "france")
    if stats is None:
        return None
    return {**stats, "checked_at": date.today().isoformat()}


async def _safe(coro, issues: dict, api_label: str) -> tuple[Any, Optional[str]]:
    try:
        return await coro, None
    except SourceUnavailable as exc:
        issues.setdefault(exc.source, exc.reason)
        return None, exc.reason
    except Exception:
        logger.exception("Erreur inattendue lors de l'appel %s", api_label)
        return None, "erreur inattendue"


async def _enrich_spec(
    spec: dict,
    current_title: str,
    user_skills: List[str],
    issues: dict,
    sem: asyncio.Semaphore,
) -> dict:
    rome_code = spec["rome_code"]
    if spec["kind"] == "current":
        salary_query = current_title
    elif spec["kind"] == "ai_target" and spec["ai_target_titles"]:
        salary_query = spec["ai_target_titles"][0]
    else:
        salary_query = spec["label"]

    async with sem:
        if rome_code:
            (sal_res, sal_err), (comp_res, comp_err), (mkt_res, mkt_err), (acc_res, acc_err) = (
                await asyncio.gather(
                    _safe(_salary(salary_query), issues, "adzuna"),
                    _safe(france_travail.get_competences(rome_code), issues, "competences"),
                    _safe(france_travail.get_market_stats(rome_code), issues, "marche"),
                    _safe(france_travail.get_access_rate(rome_code), issues, "acces_emploi"),
                )
            )
        else:
            sal_res, sal_err = await _safe(_salary(salary_query), issues, "adzuna")
            comp_res = comp_err = mkt_res = mkt_err = acc_res = acc_err = None

    if not rome_code:
        competences_val = _unavailable("Pas de code ROME — compétences non disponibles")
        offers_val = _unavailable("Pas de code ROME — données marché non disponibles")
        tension_val = _unavailable("Pas de code ROME — données marché non disponibles")
        access_val = _unavailable("Pas de code ROME — taux d'accès non disponible")
    else:
        if comp_err:
            competences_val = _unavailable(comp_err)
        elif not comp_res:
            competences_val = _unavailable("Compétences ROME non disponibles")
        else:
            common, missing = match_skills(comp_res.get("competences") or [], user_skills)
            competences_val = _sourced(
                {"common": common, "missing": missing},
                france_travail.LABELS["competences"],
                comp_res.get("source_url"),
                comp_res.get("checked_at"),
            )

        if mkt_err:
            offers_val = _unavailable(mkt_err)
            tension_val = _unavailable(mkt_err)
        else:
            if mkt_res and mkt_res.get("offres") is not None:
                offers_val = _sourced(
                    mkt_res["offres"],
                    france_travail.LABELS["marche"],
                    mkt_res.get("source_url"),
                    mkt_res.get("checked_at"),
                )
            else:
                offers_val = _unavailable("Volume d'offres non disponible")

            if mkt_res and mkt_res.get("tension") is not None:
                tension_val = _sourced(
                    mkt_res["tension"],
                    france_travail.LABELS["marche"],
                    mkt_res.get("source_url"),
                    mkt_res.get("checked_at"),
                )
            else:
                tension_val = _unavailable("Tension non disponible")

        if acc_err:
            access_val = _unavailable(acc_err)
        elif acc_res and acc_res.get("taux") is not None:
            access_val = _sourced(
                acc_res["taux"],
                france_travail.LABELS["acces_emploi"],
                acc_res.get("source_url"),
                acc_res.get("checked_at"),
            )
        else:
            access_val = _unavailable("Taux d'accès à l'emploi non disponible")

    if sal_err:
        salary_val = _unavailable(sal_err)
    elif sal_res is None:
        salary_val = _unavailable("Pas assez d'offres salariées sur Adzuna")
    else:
        salary_val = _sourced(
            {
                "min": sal_res["min"],
                "avg": sal_res["avg"],
                "max": sal_res["max"],
                "currency": sal_res["currency"],
                "sample_size": sal_res["sample_size"],
            },
            "Adzuna",
            "https://www.adzuna.fr",
            sal_res.get("checked_at"),
        )

    return {
        **spec,
        "competences": competences_val,
        "salary": salary_val,
        "offers": offers_val,
        "tension": tension_val,
        "access_rate": access_val,
    }


async def build_trajectories(db: Session) -> TrajectoriesResponse:
    """Construit l'étoile des trajectoires accessibles depuis le poste actuel."""
    event = pick_current_event(db.query(CareerEventModel).all())
    now_iso = datetime.now().isoformat()
    if event is None:
        return TrajectoriesResponse(
            current_title=None,
            message="Ajoutez un poste (événement « work ») dans Parcours pour calculer vos trajectoires.",
            generated_at=now_iso,
        )

    user_skills = [s.name for s in db.query(SkillModel).all()]
    issues: dict[str, str] = {}

    romeo_res, romeo_err = await _safe(
        france_travail.romeo_predict(event.title), issues, "romeo"
    )
    if romeo_res and romeo_res.get("code_rome"):
        current_code: Optional[str] = romeo_res["code_rome"]
        current_id = current_code
        current_spec = {
            "id": current_id,
            "label": romeo_res["libelle_rome"],
            "rome_code": current_code,
            "kind": "current",
            "hops": 0,
            "parent_id": None,
            "ai_target_titles": [],
            "rome_match": _sourced(
                {
                    "code": current_code,
                    "label": romeo_res["libelle_appellation"],
                    "score": romeo_res["score"],
                },
                france_travail.LABELS["romeo"],
                romeo_res.get("source_url"),
                romeo_res.get("checked_at"),
            ),
        }
    else:
        current_code = None
        current_id = "current"
        current_spec = {
            "id": current_id,
            "label": event.title,
            "rome_code": None,
            "kind": "current",
            "hops": 0,
            "parent_id": None,
            "ai_target_titles": [],
            "rome_match": _unavailable(romeo_err or "Intitulé non reconnu par ROMEO"),
        }

    specs_by_id: dict[str, dict] = {current_id: current_spec}
    hop1_specs: List[dict] = []
    hop2_specs: List[dict] = []
    ai_outside_specs: List[dict] = []

    if current_code:
        metier_0, _ = await _safe(france_travail.get_metier(current_code), issues, "metiers")
        if metier_0:
            for mob in (metier_0.get("mobilites") or []):
                code = mob.get("code")
                if not code or code in specs_by_id:
                    continue
                spec = {
                    "id": code,
                    "label": mob.get("libelle") or code,
                    "rome_code": code,
                    "kind": "mobility",
                    "hops": 1,
                    "parent_id": current_id,
                    "ai_target_titles": [],
                    "rome_match": _sourced(
                        {"code": code, "label": mob.get("libelle") or code},
                        france_travail.LABELS["metiers"],
                        metier_0.get("source_url"),
                        metier_0.get("checked_at"),
                    ),
                }
                specs_by_id[code] = spec
                hop1_specs.append(spec)
                if len(hop1_specs) >= MAX_HOP1:
                    break

        if hop1_specs:
            hop1_metiers = await asyncio.gather(
                *(_safe(france_travail.get_metier(h["id"]), issues, "metiers") for h in hop1_specs)
            )
            for h_spec, (m_res, _) in zip(hop1_specs, hop1_metiers):
                if not m_res:
                    continue
                added = 0
                for mob in (m_res.get("mobilites") or []):
                    code = mob.get("code")
                    if not code or code in specs_by_id:
                        continue
                    spec = {
                        "id": code,
                        "label": mob.get("libelle") or code,
                        "rome_code": code,
                        "kind": "mobility",
                        "hops": 2,
                        "parent_id": h_spec["id"],
                        "ai_target_titles": [],
                        "rome_match": _sourced(
                            {"code": code, "label": mob.get("libelle") or code},
                            france_travail.LABELS["metiers"],
                            m_res.get("source_url"),
                            m_res.get("checked_at"),
                        ),
                    }
                    specs_by_id[code] = spec
                    hop2_specs.append(spec)
                    added += 1
                    if added >= MAX_HOP2_PER_PARENT:
                        break

    ai_romeos = await asyncio.gather(
        *(_safe(france_travail.romeo_predict(t), issues, "romeo") for t in AI_TARGETS)
    )
    for target_title, (res, err) in zip(AI_TARGETS, ai_romeos):
        if res and res.get("code_rome"):
            code = res["code_rome"]
            if code in specs_by_id:
                specs_by_id[code]["ai_target_titles"].append(target_title)
            else:
                spec = {
                    "id": code,
                    "label": res["libelle_rome"],
                    "rome_code": code,
                    "kind": "ai_target",
                    "hops": None,
                    "parent_id": current_id,
                    "ai_target_titles": [target_title],
                    "rome_match": _sourced(
                        {
                            "code": code,
                            "label": res["libelle_appellation"],
                            "score": res["score"],
                        },
                        france_travail.LABELS["romeo"],
                        res.get("source_url"),
                        res.get("checked_at"),
                    ),
                }
                specs_by_id[code] = spec
                ai_outside_specs.append(spec)
        else:
            node_id = f"ai:{_slug(target_title)}"
            spec = {
                "id": node_id,
                "label": target_title,
                "rome_code": None,
                "kind": "ai_target",
                "hops": None,
                "parent_id": current_id,
                "ai_target_titles": [target_title],
                "rome_match": _unavailable(err or "Intitulé non reconnu par ROMEO"),
            }
            specs_by_id[node_id] = spec
            ai_outside_specs.append(spec)

    ordered_specs = [current_spec, *hop1_specs, *hop2_specs, *ai_outside_specs]
    sem = asyncio.Semaphore(_ENRICH_CONCURRENCY)
    enriched = await asyncio.gather(
        *(_enrich_spec(s, event.title, user_skills, issues, sem) for s in ordered_specs)
    )

    ai_pending: List[dict] = []
    time_by_id: dict[str, SourcedValue] = {}
    for item in enriched:
        if item["kind"] == "current":
            time_by_id[item["id"]] = _unavailable("Poste actuel")
            continue

        comp_val = item["competences"].value
        missing_skills = comp_val.get("missing") if isinstance(comp_val, dict) else None
        cert_est = (
            estimate_time_from_certifications(missing_skills)
            if isinstance(missing_skills, list)
            else None
        )
        if cert_est is not None:
            time_by_id[item["id"]] = _sourced(
                {
                    "hours": cert_est["hours"],
                    "months": None,
                    "certifications": cert_est["certifications"],
                    "covered": cert_est["covered"],
                    "total": cert_est["total"],
                },
                "Radar certifications (certifications.json)",
                cert_est.get("source_url"),
                cert_est.get("checked_at"),
                estimated=False,
            )
        else:
            ai_pending.append(
                {
                    "id": item["id"],
                    "label": item["label"],
                    "missing": missing_skills if isinstance(missing_skills, list) else [],
                }
            )

    if ai_pending:
        ai_estimates: dict = {}
        try:
            ai_estimates = await ai_service.estimate_transition_times(event.title, ai_pending)
        except Exception:
            logger.exception("Échec de l'estimation IA des temps de transition")

        today_str = date.today().isoformat()
        for pending in ai_pending:
            pid = pending["id"]
            months = ai_estimates.get(pid)
            if months is not None:
                time_by_id[pid] = _sourced(
                    {"months": months, "hours": None},
                    AI_SOURCE,
                    None,
                    today_str,
                    estimated=True,
                )
            else:
                time_by_id[pid] = _unavailable("Estimation IA indisponible")

    nodes = [
        TrajectoryNode(
            id=item["id"],
            label=item["label"],
            rome_code=item["rome_code"],
            kind=item["kind"],
            hops=item["hops"],
            parent_id=item["parent_id"],
            ai_target_titles=item["ai_target_titles"],
            rome_match=item["rome_match"],
            competences=item["competences"],
            estimated_time=time_by_id[item["id"]],
            salary=item["salary"],
            tension=item["tension"],
            offers=item["offers"],
            access_rate=item["access_rate"],
        )
        for item in enriched
    ]

    unavailable = [
        SourceStatus(source=src, available=False, reason=reason)
        for src, reason in issues.items()
    ]
    return TrajectoriesResponse(
        current_title=event.title,
        nodes=nodes,
        unavailable_sources=unavailable,
        generated_at=now_iso,
    )
