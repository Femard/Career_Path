from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import trajectories
from app.services.trajectories import TrajectoriesResponse

router = APIRouter(prefix="/api/trajectories", tags=["trajectories"])


@router.get("/", response_model=TrajectoriesResponse)
async def get_trajectories(db: Session = Depends(get_db)):
    try:
        return await trajectories.build_trajectories(db)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Erreur de calcul des trajectoires : {e}"
        )
