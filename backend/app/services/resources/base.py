from typing import List, Literal, Optional

from app.schemas import CamelModel


class SourceUnavailable(Exception):
    """Une source externe est indisponible (clé manquante, quota, erreur HTTP)."""

    def __init__(self, source: str, reason: str):
        self.source = source
        self.reason = reason
        super().__init__(f"{source}: {reason}")


class ResourceItem(CamelModel):
    source: Literal["youtube", "arxiv", "adzuna", "llm"]
    resource_type: Literal["video", "paper", "course", "article", "job"]
    title: str
    url: str
    author: Optional[str] = None
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    published_at: Optional[str] = None
    extra: dict = {}


class SourceStatus(CamelModel):
    source: str
    available: bool
    reason: Optional[str] = None


class AggregatedResources(CamelModel):
    videos: List[ResourceItem] = []
    papers: List[ResourceItem] = []
    courses: List[ResourceItem] = []
    unavailable_sources: List[SourceStatus] = []
