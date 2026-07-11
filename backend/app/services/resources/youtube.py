import html
import logging
import os
from typing import List

import httpx

from app.services.resources.base import ResourceItem, SourceUnavailable
from app.services.resources.cache import ttl_cache

logger = logging.getLogger("career_path.resources.youtube")

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


def is_configured() -> bool:
    return bool(os.getenv("YOUTUBE_API_KEY", "").strip())


@ttl_cache(ttl_seconds=86400)
async def search_videos(query: str, max_results: int = 6) -> List[ResourceItem]:
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        raise SourceUnavailable("youtube", "YOUTUBE_API_KEY manquante")

    params = {
        "part": "snippet",
        "type": "video",
        "q": query,
        "maxResults": max_results,
        "relevanceLanguage": "fr",
        "key": api_key,
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(SEARCH_URL, params=params)

    if resp.status_code == 403:
        # Quota (10k unités/jour, search = 100 unités) ou clé invalide
        reason = "quota YouTube dépassé ou clé invalide"
        try:
            reason = resp.json()["error"]["errors"][0].get("reason", reason)
        except Exception:
            pass
        raise SourceUnavailable("youtube", reason)
    resp.raise_for_status()

    items = []
    for entry in resp.json().get("items", []):
        video_id = entry.get("id", {}).get("videoId")
        snippet = entry.get("snippet", {})
        if not video_id:
            continue
        thumbnails = snippet.get("thumbnails", {})
        thumb = (thumbnails.get("medium") or thumbnails.get("default") or {}).get("url")
        items.append(
            ResourceItem(
                source="youtube",
                resource_type="video",
                title=html.unescape(snippet.get("title", "")),
                url=f"https://www.youtube.com/watch?v={video_id}",
                author=snippet.get("channelTitle"),
                description=snippet.get("description"),
                thumbnail_url=thumb,
                published_at=snippet.get("publishedAt"),
            )
        )
    logger.info(f"YouTube « {query} » → {len(items)} vidéos")
    return items
