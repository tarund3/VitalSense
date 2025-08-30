from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from .. import models, schemas

router = APIRouter(tags=["workouts"])  # <—  no prefix here


# ---------- helpers ------------------------------------------------------- #
def _user_exists(db: Session, user_id: int) -> bool:
    return (
        db.query(models.User.id).filter(models.User.id == user_id).first() is not None
    )


def _workout_or_404(db: Session, w_id: int) -> models.Workout:
    w = db.query(models.Workout).filter(models.Workout.id == w_id).first()
    if not w:
        raise HTTPException(status_code=404, detail="Workout not found")
    return w


# ---------- CRUD ---------------------------------------------------------- #
@router.post("/workouts", response_model=schemas.WorkoutOut, status_code=201)
def log_workout(payload: schemas.WorkoutIn, db: Session = Depends(get_db)):
    if not _user_exists(db, payload.user_id):
        raise HTTPException(status_code=404, detail="User not found")
    w = models.Workout(**payload.model_dump(exclude_none=True))
    db.add(w)
    db.commit()
    db.refresh(w)
    return w


@router.get("/users/{user_id}/workouts", response_model=List[schemas.WorkoutOut])
def list_workouts(
    user_id: int,
    db: Session = Depends(get_db),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    if not _user_exists(db, user_id):
        raise HTTPException(status_code=404, detail="User not found")

    q = db.query(models.Workout).filter(models.Workout.user_id == user_id)
    if date_from:
        q = q.filter(models.Workout.date >= date_from)
    if date_to:
        q = q.filter(models.Workout.date <= date_to)

    return q.order_by(models.Workout.date.desc()).offset(offset).limit(limit).all()


@router.get("/workouts/{id}", response_model=schemas.WorkoutOut)
def get_workout(id: int, db: Session = Depends(get_db)):
    return _workout_or_404(db, id)


@router.delete("/workouts/{id}", status_code=204)
def delete_workout(id: int, db: Session = Depends(get_db)):
    w = _workout_or_404(db, id)
    db.delete(w)
    db.commit()
