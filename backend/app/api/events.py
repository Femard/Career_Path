from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import CareerEventModel
from app.schemas import CareerEventCreate, CareerEventUpdate, CareerEventResponse

router = APIRouter(prefix="/api/events", tags=["events"])


def _get_or_404(event_id: str, db: Session) -> CareerEventModel:
    event = db.query(CareerEventModel).filter(CareerEventModel.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.get("/", response_model=List[CareerEventResponse])
def list_events(db: Session = Depends(get_db)):
    return db.query(CareerEventModel).order_by(CareerEventModel.start_year).all()


@router.post("/", response_model=CareerEventResponse, status_code=201)
def create_event(event: CareerEventCreate, db: Session = Depends(get_db)):
    db_event = CareerEventModel(**event.model_dump())
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    return db_event


@router.put("/{event_id}", response_model=CareerEventResponse)
def update_event(event_id: str, update: CareerEventUpdate, db: Session = Depends(get_db)):
    event = _get_or_404(event_id, db)
    for field, value in update.model_dump(exclude_unset=True).items():
        setattr(event, field, value)
    db.commit()
    db.refresh(event)
    return event


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: str, db: Session = Depends(get_db)):
    event = _get_or_404(event_id, db)
    db.delete(event)
    db.commit()
