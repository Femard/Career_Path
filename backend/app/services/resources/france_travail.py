import logging
import os
import time
from datetime import date
from typing import Any, List, Optional

import httpx

from app.services.resources.base import SourceUnavailable
from app.services.resources.cache import ttl_cache

logger = logging.getLogger("career_path.resources.france_travail")

SOURCE = "france_travail"
# realm= intégré dans l'URL pour éviter l'encodage %2F par httpx (repris de la branche wip)
TOKEN_URL = "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=/partenaire"
API_BASE = "https://api.francetravail.io/partenaire"
TIMEOUT = httpx.Timeout(15.0, connect=5.0)

# Un scope par API : demandés séparément pour qu'un refus n'affecte que cette donnée.
# Chemins et scopes à vérifier dans la doc francetravail.io (onglet « Documentation » de chaque API).
SCOPES = {
    "romeo": "api_romeov2",
    "metiers": "api_rome-metiersv1 nomenclatureRome",
    "competences": "api_rome-fiches-metiersv1 nomenclatureRome",
    "marche": "api_stats-offres-demandes-emploiv1 offresetdemandesemploi",
    "acces_emploi": "api_stats-perspectives-retour-emploiv1 retouremploi",
}
PATHS = {
    "romeo": "/romeo/v2/predictionMetiers",
    "metier": "/rome-metiers/v1/metiers/metier/{code}",
    "fiche": "/rome-fiches-metiers/v1/fiches-rome/fiche-metier/{code}",
    "offres": "/stats-offres-demandes-emploi/v1/indicateur/stat-offres",
    "tension": "/stats-offres-demandes-emploi/v1/indicateur/stat-tension",
    "acces_emploi": "/stats-perspectives-retour-emploi/v1/indicateur/stat-acces-emploi",
}
DOC_URLS = {  # source_url affichée dans l'UI
    "romeo": "https://francetravail.io/data/api/romeo-2",
    "metiers": "https://francetravail.io/data/api/rome-4-0-metiers",
    "competences": "https://francetravail.io/data/api/rome-4-0-fiches-metiers",
    "marche": "https://francetravail.io/data/api/marche-travail",
    "acces_emploi": "https://www.data.gouv.fr/dataservices/api-acces-a-lemploi-des-demandeurs-demploi",
}
LABELS = {
    "romeo": "France Travail — ROMEO",
    "metiers": "France Travail — ROME 4.0 Métiers",
    "competences": "France Travail — ROME 4.0 Compétences",
    "marche": "France Travail — Marché du travail",
    "acces_emploi": "France Travail — Accès à l'emploi",
}

_COMPETENCE_KEYS = {"competences", "competencesMobilisees", "savoirs", "savoirFaire"}
_NUMBER_CONTAINERS = ("listeValeursParPeriode", "indicateurs", "content", "results", "data")
_OFFRE_KEYS = ("nombreOffres", "nbOffres", "valeurPrincipaleNombre", "valeur")
_TENSION_KEYS = ("indicateurTension", "tension", "valeurPrincipaleTaux", "valeur")
_ACCES_KEYS = ("tauxAccesEmploi", "taux", "valeurPrincipaleTaux", "valeur")

_token_cache: dict[str, tuple[str, float]] = {}  # api -> (token, expires_at monotonic)


def is_configured() -> bool:
    """Indique si les identifiants OAuth2 France Travail sont renseignés."""
    return bool(
        os.getenv("FRANCE_TRAVAIL_CLIENT_ID", "").strip()
        and os.getenv("FRANCE_TRAVAIL_CLIENT_SECRET", "").strip()
    )


def _credentials() -> tuple[str, str]:
    """Lit les identifiants à l'appel pour respecter les variables d'environnement dynamiques."""
    client_id = os.getenv("FRANCE_TRAVAIL_CLIENT_ID", "").strip()
    client_secret = os.getenv("FRANCE_TRAVAIL_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise SourceUnavailable(
            SOURCE, "FRANCE_TRAVAIL_CLIENT_ID / FRANCE_TRAVAIL_CLIENT_SECRET manquantes"
        )
    return client_id, client_secret


async def _send(method: str, url: str, **kwargs) -> httpx.Response:
    """Point unique d'appel réseau vers France Travail (patché dans les tests)."""
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            return await client.request(method, url, **kwargs)
    except (httpx.TimeoutException, httpx.TransportError) as exc:
        raise SourceUnavailable(
            SOURCE, "France Travail injoignable (délai dépassé ou réseau)"
        ) from exc


async def _get_token(api: str) -> str:
    """Obtient et met en cache un jeton OAuth2 pour un scope d'API donné."""
    client_id, client_secret = _credentials()
    now = time.monotonic()
    cached = _token_cache.get(api)
    if cached is not None and now < cached[1]:
        return cached[0]

    scope = SCOPES[api]
    resp = await _send(
        "POST",
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": scope,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if resp.status_code in (400, 401, 403):
        raise SourceUnavailable(
            f"{SOURCE}:{api}",
            f"scope « {scope} » refusé — API non souscrite ?",
        )
    if not resp.is_success:
        raise SourceUnavailable(
            f"{SOURCE}:{api}",
            f"erreur HTTP {resp.status_code} à l'authentification",
        )

    body = resp.json()
    token = body.get("access_token")
    if not token:
        raise SourceUnavailable(f"{SOURCE}:{api}", "jeton OAuth2 absent de la réponse")
    expires_in = int(body.get("expires_in", 1499))
    _token_cache[api] = (token, now + expires_in - 60)
    return token


async def _call(
    api: str,
    method: str,
    path: str,
    *,
    json: Any = None,
    params: Optional[dict] = None,
) -> Any:
    """Exécute un appel authentifié à l'API France Travail."""
    token = await _get_token(api)
    resp = await _send(
        method,
        API_BASE + path,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        json=json,
        params=params,
    )
    if resp.status_code in (401, 403):
        raise SourceUnavailable(f"{SOURCE}:{api}", "accès refusé (scope non autorisé)")
    if resp.status_code == 429:
        raise SourceUnavailable(f"{SOURCE}:{api}", "limite de requêtes France Travail atteinte")
    if resp.status_code in (204, 404):
        return None
    if not resp.is_success:
        raise SourceUnavailable(f"{SOURCE}:{api}", f"erreur HTTP {resp.status_code}")
    return resp.json()


def _today() -> str:
    return date.today().isoformat()


def _parse_mobilites(data: dict, current_code: str) -> List[dict]:
    """Extrait les mobilités ROME sans doublons et sans le métier courant."""
    raw_list = data.get("mobilites") or data.get("mobilitesSortantes") or []
    if not isinstance(raw_list, list):
        return []

    seen = set()
    result: List[dict] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        target = item.get("metierCible") or item.get("metier") or item
        if not isinstance(target, dict):
            continue
        code = target.get("code") or target.get("codeRome")
        if not code or code == current_code or code in seen:
            continue
        seen.add(code)
        libelle = target.get("libelle") or target.get("libelleRome") or code
        result.append({"code": code, "libelle": libelle})
    return result


def _collect_competences(node: Any) -> List[str]:
    """Parcourt récursivement une fiche ROME pour collecter les libellés de compétences."""
    seen = set()
    collected: List[str] = []

    def _add(label: Any) -> None:
        if isinstance(label, str):
            clean = label.strip()
            if clean and clean not in seen:
                seen.add(clean)
                collected.append(clean)

    def _walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in _COMPETENCE_KEYS and isinstance(value, list):
                    for entry in value:
                        if isinstance(entry, dict) and "libelle" in entry:
                            _add(entry.get("libelle"))
                        _walk(entry)
                else:
                    _walk(value)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    _walk(node)
    return collected


def _to_number(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        try:
            return float(val.strip().replace(",", "."))
        except ValueError:
            return None
    return None


def _extract_periode(obj: dict) -> Optional[str]:
    for key in ("libellePeriode", "periode", "codePeriode"):
        val = obj.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _search_number(data: Any, keys: tuple[str, ...]) -> tuple[Optional[float], Optional[str]]:
    if isinstance(data, list):
        for item in data:
            num, per = _search_number(item, keys)
            if num is not None:
                return num, per
        return None, None

    if isinstance(data, dict):
        periode = _extract_periode(data)
        for key in keys:
            num = _to_number(data.get(key))
            if num is not None:
                return num, periode
        for container in _NUMBER_CONTAINERS:
            sub = data.get(container)
            if sub is not None:
                num, sub_per = _search_number(sub, keys)
                if num is not None:
                    return num, sub_per or periode

    return None, None


def _extract_number(data: Any, keys: tuple[str, ...]) -> tuple[Optional[float], Optional[str]]:
    """Extrait un indicateur numérique depuis une réponse statistique France Travail."""
    if data is None:
        return None, None
    num, periode = _search_number(data, keys)
    if num is None:
        logger.warning(
            "Réponse France Travail inattendue (clés %s absentes) : %s",
            keys,
            str(data)[:300],
        )
    return num, periode


@ttl_cache(ttl_seconds=86400)
async def romeo_predict(intitule: str) -> Optional[dict]:
    """Prédit le meilleur code ROME 4.0 correspondant à un intitulé libre via ROMEO v2."""
    data = await _call(
        "romeo",
        "POST",
        PATHS["romeo"],
        json={
            "appellations": [{"intitule": intitule, "identifiant": "1"}],
            "options": {"nomAppli": "career_path"},
        },
    )
    if not data:
        return None

    entries = data if isinstance(data, list) else [data]
    best: Optional[dict] = None
    best_score = -1.0
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for cand in entry.get("metiersRome") or []:
            if not isinstance(cand, dict) or not cand.get("codeRome"):
                continue
            score = _to_number(cand.get("scorePrediction"))
            score_val = score if score is not None else 0.0
            if best is None or score_val > best_score:
                best = cand
                best_score = score_val

    if best is None:
        return None

    return {
        "code_rome": best["codeRome"],
        "libelle_rome": best.get("libelleRome") or best["codeRome"],
        "libelle_appellation": best.get("libelleAppellation") or best.get("libelleRome") or intitule,
        "score": best_score,
        "checked_at": _today(),
        "source_url": DOC_URLS["romeo"],
    }


@ttl_cache(ttl_seconds=86400)
async def get_metier(code: str) -> Optional[dict]:
    """Récupère la fiche métier ROME 4.0 et ses mobilités proches."""
    data = await _call("metiers", "GET", PATHS["metier"].format(code=code))
    if not data or not isinstance(data, dict):
        return None
    resolved_code = data.get("code") or data.get("codeRome") or code
    return {
        "code": resolved_code,
        "libelle": data.get("libelle") or data.get("libelleRome") or resolved_code,
        "mobilites": _parse_mobilites(data, resolved_code),
        "checked_at": _today(),
        "source_url": DOC_URLS["metiers"],
    }


@ttl_cache(ttl_seconds=86400)
async def get_competences(code: str) -> Optional[dict]:
    """Récupère la liste des compétences d'un métier depuis les fiches ROME 4.0."""
    data = await _call("competences", "GET", PATHS["fiche"].format(code=code))
    if not data:
        return None
    return {
        "code": code,
        "competences": _collect_competences(data),
        "checked_at": _today(),
        "source_url": DOC_URLS["competences"],
    }


@ttl_cache(ttl_seconds=86400)
async def get_market_stats(
    code: str, territoire_type: str = "NAT", territoire: str = "FR"
) -> dict:
    """Récupère le volume d'offres et l'indicateur de tension pour un code ROME."""
    body = {
        "codeTypeTerritoire": territoire_type,
        "codeTerritoire": territoire,
        "codeTypeActivite": "ROME",
        "codeActivite": code,
        "codeTypePeriode": "TRIMESTRE",
    }

    offres_data = None
    tension_data = None
    offres_err: Optional[SourceUnavailable] = None
    tension_err: Optional[SourceUnavailable] = None

    try:
        offres_data = await _call("marche", "POST", PATHS["offres"], json=body)
    except SourceUnavailable as exc:
        offres_err = exc
        logger.warning("Échec stat-offres France Travail (%s) : %s", code, exc.reason)

    try:
        tension_data = await _call("marche", "POST", PATHS["tension"], json=body)
    except SourceUnavailable as exc:
        tension_err = exc
        logger.warning("Échec stat-tension France Travail (%s) : %s", code, exc.reason)

    if offres_err is not None and tension_err is not None:
        raise offres_err

    offres_num, offres_periode = (
        _extract_number(offres_data, _OFFRE_KEYS) if offres_data is not None else (None, None)
    )
    tension_num, tension_periode = (
        _extract_number(tension_data, _TENSION_KEYS) if tension_data is not None else (None, None)
    )

    return {
        "offres": int(round(offres_num)) if offres_num is not None else None,
        "tension": float(tension_num) if tension_num is not None else None,
        "periode": offres_periode or tension_periode,
        "checked_at": _today(),
        "source_url": DOC_URLS["marche"],
    }


@ttl_cache(ttl_seconds=86400)
async def get_access_rate(
    code: str, territoire_type: str = "NAT", territoire: str = "FR"
) -> dict:
    """Récupère le taux d'accès à l'emploi pour un code ROME."""
    body = {
        "codeTypeTerritoire": territoire_type,
        "codeTerritoire": territoire,
        "codeTypeActivite": "ROME",
        "codeActivite": code,
        "codeTypePeriode": "TRIMESTRE",
    }
    data = await _call("acces_emploi", "POST", PATHS["acces_emploi"], json=body)
    taux, periode = _extract_number(data, _ACCES_KEYS) if data is not None else (None, None)
    return {
        "taux": float(taux) if taux is not None else None,
        "periode": periode,
        "checked_at": _today(),
        "source_url": DOC_URLS["acces_emploi"],
    }


def clear_caches() -> None:
    """Vide le cache de jetons et les caches TTL des fonctions publiques."""
    _token_cache.clear()
    romeo_predict.cache_clear()
    get_metier.cache_clear()
    get_competences.cache_clear()
    get_market_stats.cache_clear()
    get_access_rate.cache_clear()
