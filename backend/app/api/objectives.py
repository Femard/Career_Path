from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import ObjectiveModel
from app.schemas import ObjectiveCreate, ObjectiveUpdate, ObjectiveResponse

router = APIRouter(prefix="/api/objectives", tags=["objectives"])


def _get_or_404(objective_id: str, db: Session) -> ObjectiveModel:
    objective = db.query(ObjectiveModel).filter(ObjectiveModel.id == objective_id).first()
    if not objective:
        raise HTTPException(status_code=404, detail="Objective not found")
    return objective


@router.get("/", response_model=List[ObjectiveResponse])
def list_objectives(db: Session = Depends(get_db)):
    return db.query(ObjectiveModel).order_by(ObjectiveModel.created_at).all()


@router.post("/", response_model=ObjectiveResponse, status_code=201)
def create_objective(objective: ObjectiveCreate, db: Session = Depends(get_db)):
    db_objective = ObjectiveModel(**objective.model_dump(), is_visible=True)
    db.add(db_objective)
    db.commit()
    db.refresh(db_objective)
    return db_objective


@router.patch("/{objective_id}", response_model=ObjectiveResponse)
def update_objective(objective_id: str, update: ObjectiveUpdate, db: Session = Depends(get_db)):
    objective = _get_or_404(objective_id, db)
    for field, value in update.model_dump(exclude_unset=True).items():
        setattr(objective, field, value)
    db.commit()
    db.refresh(objective)
    return objective


@router.delete("/{objective_id}", status_code=204)
def delete_objective(objective_id: str, db: Session = Depends(get_db)):
    objective = _get_or_404(objective_id, db)
    db.delete(objective)
    db.commit()
