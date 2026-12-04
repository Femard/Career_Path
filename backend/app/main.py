from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
import logging
import os
import secrets

load_dotenv()

# Configure logging — visible dans le terminal uvicorn
logging.basicConfig(
    level=logging.INFO,
    format="\033[36m%(asctime)s\033[0m \033[1m%(name)s\033[0m %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)

from app.database import create_tables
from app.api.events import router as events_router
from app.api.paths import router as paths_router
from app.api.market import router as market_router
from app.api.objectives import router as objectives_router
from app.api.resources import router as resources_router
from app.api.simulations import router as simulations_router
from app.api.skills import router as skills_router
from app.api.certifications import router as certifications_router
from app.services.ai_service import get_ai_info

app = FastAPI(
    title="Career Path API",
    description="API de visualisation et planification de carrière avec IA",
    version="1.0.0",
)

# Accès protégé par clé (utilisateur unique) — lu à chaque requête
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


def _get_access_key() -> str:
    return os.getenv("APP_ACCESS_KEY", "").strip()


@app.middleware("http")
async def require_access_key(request: Request, call_next):
    access_key = _get_access_key()
    if not access_key or request.method == "OPTIONS":
        return await call_next(request)
    path = request.url.path
    if path.startswith(_DOCS_PATHS):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    if path == "/api" or path.startswith("/api/"):
        provided = request.headers.get("X-API-Key", "")
        if not secrets.compare_digest(provided.encode(), access_key.encode()):
            return JSONResponse(
                status_code=401,
                content={"detail": "Clé d'accès invalide ou manquante"},
            )
    return await call_next(request)


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(events_router)
app.include_router(paths_router)
app.include_router(market_router)
app.include_router(objectives_router)
app.include_router(resources_router)
app.include_router(simulations_router)
app.include_router(skills_router)
app.include_router(certifications_router)


@app.on_event("startup")
async def startup():
    create_tables()
    info = get_ai_info()
    logger = logging.getLogger("career_path")
    logger.info(f"🚀 Fournisseur IA : {info['provider'].upper()} — modèle : {info['model']}")
    if not _get_access_key():
        logger.warning("⚠️  APP_ACCESS_KEY non définie : l'API est accessible sans authentification (dev local uniquement)")


@app.get("/")
def root():
    return {"name": "Career Path API", "version": "1.0.0", "status": "running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return get_ai_info()
