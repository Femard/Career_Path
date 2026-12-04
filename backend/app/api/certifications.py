from datetime import date
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CertificationProgressModel, ObjectiveModel, SkillModel
from app.schemas import (
    Certification,
    CertificationProgressResponse,
    CertificationProgressUpdate,
    CertificationResponse,
)
from app.services.resources import certifications

router = APIRouter(prefix="/api/certifications", tags=["certifications"])


def _catalog_by_id() -> Dict[str, Certification]:
    return {c.id: c for c in certifications.load_catalog()}


def _get_cert_or_404(cert_id: str) -> Certification:
    cert = _catalog_by_id().get(cert_id)
    if not cert:
        raise HTTPException(status_code=404, detail="Certification introuvable")
    return cert


def _progress_response(
    row: CertificationProgressModel,
    names: Dict[str, str],
) -> CertificationProgressResponse:
    return CertificationProgressResponse(
        certification_id=row.certification_id,
        name=names.get(row.certification_id),
        status=row.status,
        started_at=row.started_at,
        obtained_at=row.obtained_at,
        notes=row.notes,
    )


@router.get("/progress", response_model=List[CertificationProgressResponse])
def list_progress(db: Session = Depends(get_db)):
    names = {c.id: c.name for c in certifications.load_catalog()}
    rows = (
        db.query(CertificationProgressModel)
        .order_by(CertificationProgressModel.updated_at.desc())
        .all()
    )
    return [_progress_response(r, names) for r in rows]


@router.get("/", response_model=List[CertificationResponse])
async def list_certifications(
    publisher: Optional[str] = None,
    type_: Optional[str] = Query(None, alias="type"),
    max_cost: Optional[float] = None,
    cpf: Optional[bool] = None,
    level: Optional[str] = None,
    target_role: Optional[str] = None,
    db: Session = Depends(get_db),
):
    catalog = certifications.load_catalog()
    filtered = certifications.filter_catalog(
        catalog,
        publisher=publisher,
        type_=type_,
        max_cost=max_cost,
        cpf=cpf,
        level=level,
    )
    names = {c.id: c.name for c in catalog}
    skills = db.query(SkillModel).all()
    objectives = db.query(ObjectiveModel).all()
    progress_rows = db.query(CertificationProgressModel).all()
    progress_by_id = {
        r.certification_id: _progress_response(r, names)
        for r in progress_rows
    }
    return await certifications.score_certifications(
        filtered,
        skills,
        objectives,
        progress_by_id,
        target_role=target_role,
    )


@router.get("/{cert_id}", response_model=CertificationResponse)
async def get_certification(
    cert_id: str,
    target_role: Optional[str] = None,
    db: Session = Depends(get_db),
):
    cert = _get_cert_or_404(cert_id)
    skills = db.query(SkillModel).all()
    objectives = db.query(ObjectiveModel).all()
    row = (
        db.query(CertificationProgressModel)
        .filter(CertificationProgressModel.certification_id == cert_id)
        .first()
    )
    progress_by_id = (
        {cert_id: _progress_response(row, {cert.id: cert.name})}
        if row
        else {}
    )
    results = await certifications.score_certifications(
        [cert],
        skills,
        objectives,
        progress_by_id,
        target_role=target_role,
    )
    return results[0]


@router.put("/{cert_id}/progress", response_model=CertificationProgressResponse)
def upsert_progress(
    cert_id: str,
    update: CertificationProgressUpdate,
    db: Session = Depends(get_db),
):
    cert = _get_cert_or_404(cert_id)
    row = (
        db.query(CertificationProgressModel)
        .filter(CertificationProgressModel.certification_id == cert_id)
        .first()
    )
    if row is None:
        row = CertificationProgressModel(certification_id=cert_id)
        db.add(row)

    for field, value in update.model_dump(exclude_unset=True).items():
        setattr(row, field, value)

    if row.status == "in_progress" and row.started_at is None:
        row.started_at = date.today()
    if row.status == "obtained" and row.obtained_at is None:
        row.obtained_at = date.today()

    db.commit()
    db.refresh(row)
    return _progress_response(row, {cert.id: cert.name})


@router.delete("/{cert_id}/progress", status_code=204)
def delete_progress(cert_id: str, db: Session = Depends(get_db)):
    row = (
        db.query(CertificationProgressModel)
        .filter(CertificationProgressModel.certification_id == cert_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Progression introuvable")
    db.delete(row)
    db.commit()
