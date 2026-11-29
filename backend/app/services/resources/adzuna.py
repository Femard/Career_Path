import logging
import os
from datetime import datetime, timezone
from typing import List, Optional
from urllib.parse import quote_plus

import httpx

from app.services.resources.base import ResourceItem, SourceUnavailable
from app.services.resources.cache import ttl_cache

logger = logging.getLogger("career_path.resources.adzuna")

API_BASE = "https://api.adzuna.com/v1/api/jobs"

# Pays couverts par Adzuna (nom FR/EN → code) et devise associée
COUNTRY_CODES = {
    "france": "fr", "royaume-uni": "gb", "uk": "gb", "united kingdom": "gb",
    "angleterre": "gb", "états-unis": "us", "etats-unis": "us", "usa": "us",
    "united states": "us", "allemagne": "de", "germany": "de", "deutschland": "de",
    "canada": "ca", "australie": "au", "australia": "au", "espagne": "es",
    "spain": "es", "italie": "it", "italy": "it", "pays-bas": "nl",
    "netherlands": "nl", "belgique": "be", "belgium": "be", "suisse": "ch",
    "switzerland": "ch", "autriche": "at", "austria": "at", "pologne": "pl",
    "poland": "pl", "brésil": "br", "bresil": "br", "brazil": "br",
    "inde": "in", "india": "in", "singapour": "sg", "singapore": "sg",
    "afrique du sud": "za", "south africa": "za", "nouvelle-zélande": "nz",
    "nouvelle-zelande": "nz", "new zealand": "nz", "mexique": "mx", "mexico": "mx",
}

CURRENCY_BY_CODE = {
    "fr": "EUR", "de": "EUR", "es": "EUR", "it": "EUR", "nl": "EUR", "be": "EUR",
    "at": "EUR", "gb": "GBP", "us": "USD", "ca": "CAD", "au": "AUD", "ch": "CHF",
    "pl": "PLN", "br": "BRL", "in": "INR", "sg": "SGD", "za": "ZAR", "nz": "NZD",
    "mx": "MXN",
}

SITE_BY_CODE = {
    "fr": "https://www.adzuna.fr",
    "gb": "https://www.adzuna.co.uk",
    "de": "https://www.adzuna.de",
}


def country_to_code(country: str) -> Optional[str]:
    c = (country or "").strip().lower()
    if len(c) == 2 and c in CURRENCY_BY_CODE:
        return c
    return COUNTRY_CODES.get(c)


def is_configured() -> bool:
    return bool(os.getenv("ADZUNA_APP_ID", "").strip() and os.getenv("ADZUNA_APP_KEY", "").strip())


def _credentials() -> dict:
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        raise SourceUnavailable("adzuna", "ADZUNA_APP_ID / ADZUNA_APP_KEY manquantes")
    return {"app_id": app_id, "app_key": app_key}


async def _search(
    role: str,
    country_code: str,
    city: Optional[str],
    per_page: int,
    *,
    phrase: bool = False,
) -> dict:
    params = {
        **_credentials(),
        ("what_phrase" if phrase else "what"): role,
        "results_per_page": per_page,
        "content-type": "application/json",
    }
    if city:
        params["where"] = city
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(f"{API_BASE}/{country_code}/search/1", params=params)
    if resp.status_code in (401, 403):
        raise SourceUnavailable("adzuna", "identifiants Adzuna invalides")
    if resp.status_code == 429:
        raise SourceUnavailable("adzuna", "limite de requêtes Adzuna atteinte")
    resp.raise_for_status()
    return resp.json()


@ttl_cache(ttl_seconds=86400)
async def get_salary_stats(role: str, country: str, city: Optional[str] = None) -> Optional[dict]:
    """Statistiques salariales agrégées depuis les offres réelles.

    Retourne None si le pays n'est pas couvert ou si trop peu d'offres ont un salaire.
    """
    code = country_to_code(country)
    if not code:
        logger.info(f"Adzuna : pays non couvert « {country} »")
        return None

    data = await _search(role, code, city, per_page=50)
    salaries = []
    for job in data.get("results", []):
        smin, smax = job.get("salary_min"), job.get("salary_max")
        if smin and smax and smin > 1000:  # écarte les salaires horaires/mensuels aberrants
            salaries.append(((smin + smax) / 2, smin, smax))
    if len(salaries) < 3:
        logger.info(f"Adzuna : trop peu d'offres salariées pour « {role} » ({city}, {country})")
        return None

    mids = sorted(s[0] for s in salaries)
    return {
        "currency": CURRENCY_BY_CODE.get(code, "EUR"),
        "min": int(min(s[1] for s in salaries)),
        "avg": int(sum(mids) / len(mids)),
        "max": int(max(s[2] for s in salaries)),
        "sample_size": len(salaries),
        "source": "adzuna",
    }


@ttl_cache(ttl_seconds=86400)
async def search_jobs(role: str, country: str, city: Optional[str] = None, max_results: int = 5) -> List[ResourceItem]:
    code = country_to_code(country)
    if not code:
        raise SourceUnavailable("adzuna", f"pays non couvert par Adzuna : {country}")

    data = await _search(role, code, city, per_page=max_results)
    items = []
    for job in data.get("results", []):
        items.append(
            ResourceItem(
                source="adzuna",
                resource_type="job",
                title=job.get("title", ""),
                url=job.get("redirect_url", ""),
                author=(job.get("company") or {}).get("display_name"),
                description=(job.get("description") or "")[:400],
                published_at=job.get("created"),
                extra={
                    "salaryMin": job.get("salary_min"),
                    "salaryMax": job.get("salary_max"),
                    "location": (job.get("location") or {}).get("display_name"),
                },
            )
        )
    return items


@ttl_cache(ttl_seconds=86400)
async def get_certification_stats(query: str, country_code: str) -> dict:
    """Nombre d'offres citant la phrase exacte + salaire moyen de ces offres (si ≥ 3 salaires)."""
    data = await _search(query, country_code, None, per_page=50, phrase=True)
    mids = []
    for job in data.get("results", []):
        smin, smax = job.get("salary_min"), job.get("salary_max")
        if smin and smax and smin > 1000:
            mids.append((smin + smax) / 2)
    site = SITE_BY_CODE.get(country_code, "https://www.adzuna.com")
    return {
        "country": country_code,
        "count": int(data.get("count") or 0),
        "avg_salary": int(sum(mids) / len(mids)) if len(mids) >= 3 else None,
        "salary_sample_size": len(mids),
        "currency": CURRENCY_BY_CODE.get(country_code, "EUR"),
        "source_url": f"{site}/search?q={quote_plus(query)}",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
