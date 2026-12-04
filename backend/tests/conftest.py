import os

# Doit être défini avant tout import de app.database / app.main
os.environ["DATABASE_URL"] = "sqlite://"
# CORS est configuré à l'import de app.main : on fige la valeur pour que le backend/.env
# local (load_dotenv ne surcharge pas une variable déjà définie) n'influence pas les tests
os.environ["CORS_ORIGINS"] = "http://localhost:3000"
os.environ.pop("ADZUNA_APP_ID", None)
os.environ.pop("ADZUNA_APP_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import models  # noqa: F401, E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import ai_service  # noqa: E402
from app.services.resources import adzuna, arxiv, certifications, youtube  # noqa: E402
from app.services.resources.base import SourceUnavailable  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Empêche tout appel réseau réel vers les fournisseurs IA ou API externes."""

    async def _forbid_network(*args, **kwargs):
        raise RuntimeError("appel réseau interdit en test")

    async def _forbid_adzuna(*args, **kwargs):
        raise SourceUnavailable("adzuna", "désactivé en test")

    monkeypatch.setattr(ai_service, "_call_claude", _forbid_network)
    monkeypatch.setattr(ai_service, "_call_ollama", _forbid_network)
    monkeypatch.setattr(ai_service, "_call_gemini", _forbid_network)
    monkeypatch.setattr(adzuna, "_search", _forbid_adzuna)
    monkeypatch.setattr(youtube, "search_videos", _forbid_network)
    monkeypatch.setattr(arxiv, "search_papers", _forbid_network)

    monkeypatch.delenv("ADZUNA_APP_ID", raising=False)
    monkeypatch.delenv("ADZUNA_APP_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("APP_ACCESS_KEY", raising=False)

    adzuna.get_salary_stats.cache_clear()
    adzuna.search_jobs.cache_clear()
    adzuna.get_certification_stats.cache_clear()
    certifications._ai_demand_estimates.cache_clear()


@pytest.fixture
def db_session():
    """Fournit une session SQLite en mémoire isolée par test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    """Client FastAPI avec override de get_db (sans déclencher startup)."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def fake_ai(monkeypatch):
    """Remplace ai_service._call_ai par une file de réponses factices."""

    def set_responses(*raws: str):
        queue = list(raws)
        calls = []

        async def _fake_call_ai(
            prompt: str,
            task: str = "generation",
            max_tokens: int = 2048,
            temperature: float = 0.2,
        ) -> str:
            calls.append(
                {
                    "prompt": prompt,
                    "task": task,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                }
            )
            if not queue:
                raise AssertionError("Plus de réponses factices disponibles pour _call_ai")
            return queue.pop(0)

        monkeypatch.setattr(ai_service, "_call_ai", _fake_call_ai)
        return calls

    return set_responses
