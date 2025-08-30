from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/users", tags=["users"])


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def _get_user_or_404(db: Session, user_id: int) -> models.User:
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# --------------------------------------------------------------------------- #
# CRUD                                                                         #
# --------------------------------------------------------------------------- #
@router.post("/", response_model=schemas.UserOut, status_code=201)
def create_user(payload: schemas.UserIn, db: Session = Depends(get_db)):
    user = models.User(**payload.model_dump(exclude_none=True))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")
    db.refresh(user)
    return user


@router.get("/{id}", response_model=schemas.UserOut)
def get_user(id: int, db: Session = Depends(get_db)):
    return _get_user_or_404(db, id)


@router.get("/", response_model=List[schemas.UserOut])
def list_users(
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return (
        db.query(models.User).order_by(models.User.id).offset(offset).limit(limit).all()
    )


@router.patch("/{id}", response_model=schemas.UserOut)
def update_user(id: int, payload: schemas.UserIn, db: Session = Depends(get_db)):
    user = _get_user_or_404(db, id)
    update_data = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not update_data:
        return user  # nothing to change
    for key, value in update_data.items():
        setattr(user, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")
    db.refresh(user)
    return user
