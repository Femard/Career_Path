from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.models import SavedResourceModel
from app.schemas import SavedResourceCreate, SavedResourceResponse
from app.services.resources import aggregator
from app.services.resources.base import AggregatedResources, SourceStatus

router = APIRouter(prefix="/api/resources", tags=["resources"])


@router.get("/search", response_model=AggregatedResources)
async def search_resources(
    q: str = Query(..., min_length=2),
    context: Optional[str] = None,
    categories: Optional[str] = None,
):
    cats = [c.strip() for c in categories.split(",") if c.strip()] if categories else None
    return await aggregator.search_resources(q, context=context, categories=cats)


@router.get("/status", response_model=List[SourceStatus])
def sources_status():
    return aggregator.get_source_statuses()


@router.get("/saved", response_model=List[SavedResourceResponse])
def list_saved(db: Session = Depends(get_db)):
    return (
        db.query(SavedResourceModel)
        .order_by(SavedResourceModel.created_at.desc())
        .all()
    )


@router.post("/saved", response_model=SavedResourceResponse, status_code=201)
def save_resource(resource: SavedResourceCreate, db: Session = Depends(get_db)):
    existing = db.query(SavedResourceModel).filter(SavedResourceModel.url == resource.url).first()
    if existing:
        raise HTTPException(status_code=409, detail="Ressource déjà enregistrée")
    db_resource = SavedResourceModel(**resource.model_dump())
    db.add(db_resource)
    db.commit()
    db.refresh(db_resource)
    return db_resource


@router.delete("/saved/{resource_id}", status_code=204)
def delete_saved(resource_id: str, db: Session = Depends(get_db)):
    resource = db.query(SavedResourceModel).filter(SavedResourceModel.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Ressource introuvable")
    db.delete(resource)
    db.commit()
