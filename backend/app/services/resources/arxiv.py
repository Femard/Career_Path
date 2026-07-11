import logging
import xml.etree.ElementTree as ET
from typing import List

import httpx

from app.services.resources.base import ResourceItem, SourceUnavailable
from app.services.resources.cache import ttl_cache

logger = logging.getLogger("career_path.resources.arxiv")

API_URL = "http://export.arxiv.org/api/query"
_NS = {"atom": "http://www.w3.org/2005/Atom"}


@ttl_cache(ttl_seconds=86400)
async def search_papers(query: str, max_results: int = 5) -> List[ResourceItem]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(API_URL, params=params)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
    except SourceUnavailable:
        raise
    except Exception as e:
        raise SourceUnavailable("arxiv", f"erreur arXiv : {e}") from e

    items = []
    for entry in root.findall("atom:entry", _NS):
        title = (entry.findtext("atom:title", "", _NS) or "").strip().replace("\n", " ")
        url = (entry.findtext("atom:id", "", _NS) or "").strip()
        summary = (entry.findtext("atom:summary", "", _NS) or "").strip().replace("\n", " ")
        published = (entry.findtext("atom:published", "", _NS) or "").strip()
        authors = [
            (a.findtext("atom:name", "", _NS) or "").strip()
            for a in entry.findall("atom:author", _NS)
        ]
        if not title or not url:
            continue
        items.append(
            ResourceItem(
                source="arxiv",
                resource_type="paper",
                title=title,
                url=url,
                author=", ".join(a for a in authors if a)[:200] or None,
                description=summary[:500] or None,
                published_at=published or None,
            )
        )
    logger.info(f"arXiv « {query} » → {len(items)} articles")
    return items
