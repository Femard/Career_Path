import asyncio
import logging
from typing import List, Optional

from app.services import ai_service
from app.services.resources import adzuna, arxiv, youtube
from app.services.resources.base import (
    AggregatedResources,
    ResourceItem,
    SourceStatus,
    SourceUnavailable,
)

logger = logging.getLogger("career_path.resources")

ALL_CATEGORIES = ["videos", "papers", "courses"]


def get_source_statuses() -> List[SourceStatus]:
    return [
        SourceStatus(
            source="youtube",
            available=youtube.is_configured(),
            reason=None if youtube.is_configured() else "YOUTUBE_API_KEY manquante",
        ),
        SourceStatus(source="arxiv", available=True),
        SourceStatus(
            source="adzuna",
            available=adzuna.is_configured(),
            reason=None if adzuna.is_configured() else "ADZUNA_APP_ID / ADZUNA_APP_KEY manquantes",
        ),
        SourceStatus(source="llm", available=True),
    ]


async def _youtube_task(queries: List[str]) -> List[ResourceItem]:
    # ≤ 2 variantes de requête pour préserver le quota (search = 100 unités)
    results = await asyncio.gather(
        *(youtube.search_videos(q, max_results=5) for q in queries[:2])
    )
    seen, videos = set(), []
    for batch in results:
        for item in batch:
            if item.url not in seen:
                seen.add(item.url)
                videos.append(item)
    return videos


async def _courses_task(query: str, context: Optional[str]) -> List[ResourceItem]:
    courses = await ai_service.suggest_courses(query, context)
    items = []
    for c in courses:
        items.append(
            ResourceItem(
                source="llm",
                resource_type="course",
                title=c.get("title", ""),
                url=c.get("url") or "",
                author=c.get("provider"),
                description=c.get("description"),
                extra={"costEstimate": c.get("cost_estimate") or c.get("costEstimate")},
            )
        )
    return items


async def search_resources(
    query: str,
    context: Optional[str] = None,
    categories: Optional[List[str]] = None,
) -> AggregatedResources:
    categories = [c for c in (categories or ALL_CATEGORIES) if c in ALL_CATEGORIES] or ALL_CATEGORIES

    # Expansion de la requête par le LLM (facultative — la requête brute reste le fallback)
    queries = [query]
    if context:
        try:
            expanded = await ai_service.build_resource_queries(query, context)
            if expanded:
                queries = expanded
        except Exception as e:
            logger.warning(f"Expansion de requête IA échouée, requête brute utilisée : {e}")

    tasks, labels = [], []
    if "videos" in categories:
        tasks.append(_youtube_task(queries))
        labels.append("youtube")
    if "papers" in categories:
        tasks.append(arxiv.search_papers(queries[0], max_results=5))
        labels.append("arxiv")
    if "courses" in categories:
        tasks.append(_courses_task(query, context))
        labels.append("llm")

    results = await asyncio.gather(*tasks, return_exceptions=True)

    aggregated = AggregatedResources()
    for label, result in zip(labels, results):
        if isinstance(result, SourceUnavailable):
            aggregated.unavailable_sources.append(
                SourceStatus(source=result.source, available=False, reason=result.reason)
            )
            continue
        if isinstance(result, BaseException):
            logger.error(f"Source {label} en erreur : {result}")
            aggregated.unavailable_sources.append(
                SourceStatus(source=label, available=False, reason=str(result))
            )
            continue
        if label == "youtube":
            aggregated.videos = result
        elif label == "arxiv":
            aggregated.papers = result
        elif label == "llm":
            aggregated.courses = result

    return aggregated
