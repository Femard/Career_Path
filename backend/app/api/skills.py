from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import SkillModel
from app.schemas import (
    GapAnalysisRequest,
    SkillCreate,
    SkillGap,
    SkillResponse,
    SkillUpdate,
)
from app.services import ai_service

router = APIRouter(prefix="/api/skills", tags=["skills"])


def _get_or_404(skill_id: str, db: Session) -> SkillModel:
    skill = db.query(SkillModel).filter(SkillModel.id == skill_id).first()
    if not skill:
        raise HTTPException(status_code=404, detail="Compétence introuvable")
    return skill


@router.get("/", response_model=List[SkillResponse])
def list_skills(db: Session = Depends(get_db)):
    return db.query(SkillModel).order_by(SkillModel.category, SkillModel.name).all()


@router.post("/", response_model=SkillResponse, status_code=201)
def create_skill(skill: SkillCreate, db: Session = Depends(get_db)):
    existing = db.query(SkillModel).filter(SkillModel.name == skill.name).first()
    if existing:
        raise HTTPException(status_code=409, detail="Compétence déjà enregistrée")
    db_skill = SkillModel(**skill.model_dump())
    db.add(db_skill)
    db.commit()
    db.refresh(db_skill)
    return db_skill


@router.put("/{skill_id}", response_model=SkillResponse)
def update_skill(skill_id: str, update: SkillUpdate, db: Session = Depends(get_db)):
    skill = _get_or_404(skill_id, db)
    for field, value in update.model_dump(exclude_unset=True).items():
        setattr(skill, field, value)
    db.commit()
    db.refresh(skill)
    return skill


@router.delete("/{skill_id}", status_code=204)
def delete_skill(skill_id: str, db: Session = Depends(get_db)):
    skill = _get_or_404(skill_id, db)
    db.delete(skill)
    db.commit()


@router.post("/gap-analysis", response_model=SkillGap)
async def gap_analysis(request: GapAnalysisRequest, db: Session = Depends(get_db)):
    skills = db.query(SkillModel).all()
    try:
        return await ai_service.analyze_skill_gap(
            skills, request.objective_title, request.location
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"Erreur de parsing IA : {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur d'analyse : {e}")
