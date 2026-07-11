import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import CareerEventModel, ScenarioModel, SkillModel
from app.schemas import (
    CompareRequest,
    ComparisonResponse,
    ScenarioCreate,
    ScenarioResponse,
)
from app.services import ai_service
from app.services.resources import adzuna

logger = logging.getLogger("career_path.simulations")

router = APIRouter(prefix="/api/simulations", tags=["simulations"])


def _get_or_404(scenario_id: str, db: Session) -> ScenarioModel:
    scenario = db.query(ScenarioModel).filter(ScenarioModel.id == scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scénario introuvable")
    return scenario


@router.get("/", response_model=List[ScenarioResponse])
def list_scenarios(db: Session = Depends(get_db)):
    return db.query(ScenarioModel).order_by(ScenarioModel.created_at).all()


@router.post("/", response_model=ScenarioResponse, status_code=201)
def create_scenario(scenario: ScenarioCreate, db: Session = Depends(get_db)):
    db_scenario = ScenarioModel(**scenario.model_dump(), status="draft")
    db.add(db_scenario)
    db.commit()
    db.refresh(db_scenario)
    return db_scenario


@router.post("/compare", response_model=ComparisonResponse)
async def compare_scenarios(request: CompareRequest, verdict: bool = True, db: Session = Depends(get_db)):
    scenarios = (
        db.query(ScenarioModel)
        .filter(ScenarioModel.id.in_(request.ids), ScenarioModel.status == "ready")
        .all()
    )
    if len(scenarios) < 2:
        raise HTTPException(
            status_code=422,
            detail="Il faut au moins 2 scénarios simulés (statut « ready ») pour comparer",
        )

    verdict_text = None
    if verdict:
        try:
            verdict_text = await ai_service.compare_scenarios(scenarios)
        except Exception as e:
            logger.error(f"Verdict IA indisponible : {e}")

    return ComparisonResponse(
        scenarios=[ScenarioResponse.model_validate(s) for s in scenarios],
        verdict=verdict_text,
    )


@router.get("/{scenario_id}", response_model=ScenarioResponse)
def get_scenario(scenario_id: str, db: Session = Depends(get_db)):
    return _get_or_404(scenario_id, db)


@router.delete("/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: str, db: Session = Depends(get_db)):
    scenario = _get_or_404(scenario_id, db)
    db.delete(scenario)
    db.commit()


@router.post("/{scenario_id}/generate", response_model=ScenarioResponse)
async def generate_simulation(scenario_id: str, db: Session = Depends(get_db)):
    scenario = _get_or_404(scenario_id, db)
    events = db.query(CareerEventModel).order_by(CareerEventModel.start_year).all()
    skills = db.query(SkillModel).all()

    # Données salariales réelles si le pays est couvert et les clés présentes
    adzuna_stats = None
    try:
        adzuna_stats = await adzuna.get_salary_stats(
            scenario.target_role, scenario.country, scenario.city
        )
    except Exception as e:
        logger.info(f"Adzuna indisponible, estimation IA utilisée : {e}")

    try:
        result = await ai_service.generate_simulation(events, skills, scenario, adzuna_stats)
    except ValueError as e:
        scenario.status = "error"
        scenario.error = str(e)
        db.commit()
        raise HTTPException(status_code=422, detail=f"Erreur de parsing IA : {e}")
    except Exception as e:
        scenario.status = "error"
        scenario.error = str(e)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Erreur de simulation : {e}")

    scenario.result = result.model_dump(by_alias=True)
    scenario.status = "ready"
    scenario.error = None
    db.commit()
    db.refresh(scenario)
    return scenario
