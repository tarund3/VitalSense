from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from .. import models, schemas

router = APIRouter(tags=["sleep"])


# ---------- helpers ------------------------------------------------------- #
def _user_exists(db: Session, user_id: int) -> bool:
    return (
        db.query(models.User.id).filter(models.User.id == user_id).first() is not None
    )


def _log_or_404(db: Session, log_id: int) -> models.SleepLog:
    log = db.query(models.SleepLog).filter(models.SleepLog.id == log_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Sleep log not found")
    return log


# ---------- CRUD ---------------------------------------------------------- #
@router.post("/sleep", response_model=schemas.SleepLogOut, status_code=201)
def log_sleep(payload: schemas.SleepLogIn, db: Session = Depends(get_db)):
    if not _user_exists(db, payload.user_id):
        raise HTTPException(status_code=404, detail="User not found")
    s = models.SleepLog(**payload.model_dump(exclude_none=True))
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.get("/users/{user_id}/sleep", response_model=List[schemas.SleepLogOut])
def list_sleep(
    user_id: int,
    db: Session = Depends(get_db),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    if not _user_exists(db, user_id):
        raise HTTPException(status_code=404, detail="User not found")

    q = db.query(models.SleepLog).filter(models.SleepLog.user_id == user_id)
    if date_from:
        q = q.filter(models.SleepLog.date >= date_from)
    if date_to:
        q = q.filter(models.SleepLog.date <= date_to)

    return q.order_by(models.SleepLog.date.desc()).offset(offset).limit(limit).all()


@router.patch("/sleep/{id}", response_model=schemas.SleepLogOut)
def update_sleep(id: int, payload: schemas.SleepLogIn, db: Session = Depends(get_db)):
    log = _log_or_404(db, id)
    for k, v in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(log, k, v)
    db.commit()
    db.refresh(log)
    return log


@router.delete("/sleep/{id}", status_code=204)
def delete_sleep(id: int, db: Session = Depends(get_db)):
    log = _log_or_404(db, id)
    db.delete(log)
    db.commit()
