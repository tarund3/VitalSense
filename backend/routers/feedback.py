from typing import List, Dict, Any, Optional
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from .. import models, schemas
from ..deps import get_coach

from rag.safety import sanitize_feedback  # in case we want extra safety

router = APIRouter(prefix="/feedback", tags=["feedback"])


# ---------------- Existing helpers & CRUD (unchanged) ---------------------- #
def _get_feedback_or_404(db: Session, fb_id: int) -> models.FeedbackHistory:
    fb = (
        db.query(models.FeedbackHistory)
        .filter(models.FeedbackHistory.id == fb_id)
        .first()
    )
    if not fb:
        raise HTTPException(status_code=404, detail="Feedback entry not found")
    return fb


def _check_user_exists(db: Session, user_id: int) -> None:
    if not db.query(models.User.id).filter(models.User.id == user_id).first():
        raise HTTPException(status_code=404, detail="User not found")


@router.post("/", response_model=schemas.FeedbackHistoryOut, status_code=201)
def store_feedback(payload: schemas.FeedbackHistoryIn, db: Session = Depends(get_db)):
    _check_user_exists(db, payload.user_id)
    fb = models.FeedbackHistory(**payload.model_dump(exclude_none=True))
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb


@router.get(
    "/users/{user_id}/feedback", response_model=List[schemas.FeedbackHistoryOut]
)
def list_feedback(
    user_id: int,
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    _check_user_exists(db, user_id)
    return (
        db.query(models.FeedbackHistory)
        .filter(models.FeedbackHistory.user_id == user_id)
        .order_by(models.FeedbackHistory.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/{id}", response_model=schemas.FeedbackHistoryOut)
def get_feedback(id: int, db: Session = Depends(get_db)):
    return _get_feedback_or_404(db, id)


# --------------------------- NEW ENDPOINT ---------------------------------- #
class _GenBody(schemas.BaseModel):
    query: Optional[str] = None


@router.post(
    "/users/{user_id}/generate-feedback",
    status_code=200,
    summary="Generate and store feedback via Coach pipeline",
)
def generate_feedback_endpoint(
    user_id: int,
    body: _GenBody,
    db: Session = Depends(get_db),
    coach=Depends(get_coach),
):
    """Synchronously generate feedback using the Coach pipeline."""
    _check_user_exists(db, user_id)

    start_t = time.time()
    payload: Dict[str, Any] = coach.generate_feedback(user_id, body.query)
    duration = time.time() - start_t

    # Guardrail: if generation took >10s, regenerate via fallback rule (already handled inside coach)
    if duration > 10:
        payload["insights"].append("LLM timeout; fallback advice provided.")

    # Extra safety layer
    payload = sanitize_feedback(payload)

    fb = models.FeedbackHistory(
        user_id=user_id,
        source=payload.get("source", "rule"),
        payload=payload,
        latency_ms=int(payload.get("latency_ms", duration * 1000)),
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)

    return {
        "feedback_id": fb.id,
        "payload": payload,
        "latency_ms": fb.latency_ms,
        "source": fb.source,
    }
