"""
Pydantic request/response models for VitalSense v1.

Fix: avoid naming collision between the `date` field *name* and the
imported `date` class by qualifying with `datetime.date`.
"""

from __future__ import annotations

import datetime as dt
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# --------------------------------------------------------------------------- #
# Base                                                                        #
# --------------------------------------------------------------------------- #


class _BaseOrmSchema(BaseModel):
    """Adds SQLAlchemy → Pydantic conversion flags."""

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- #
# Enums                                                                       #
# --------------------------------------------------------------------------- #


class ExperienceLevel(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


# --------------------------------------------------------------------------- #
# User                                                                         #
# --------------------------------------------------------------------------- #


class UserIn(BaseModel):
    name: Optional[str] = Field(None, max_length=120)
    email: str = Field(..., max_length=320)
    goals: Optional[str] = None
    experience_level: ExperienceLevel = ExperienceLevel.beginner
    equipment: Optional[str] = None
    sleep_target_hours: Optional[float] = Field(None, ge=0)
    nutrition_style: Optional[str] = None
    constraints: Optional[str] = None


class UserOut(_BaseOrmSchema, UserIn):
    id: int
    created_at: datetime


# --------------------------------------------------------------------------- #
# Workout                                                                      #
# --------------------------------------------------------------------------- #


class WorkoutIn(BaseModel):
    user_id: int
    date: dt.date | None = Field(default_factory=dt.date.today)
    activity: str
    sets: int = Field(..., ge=1)
    reps: int = Field(..., ge=1)
    weight: float = Field(..., ge=0)
    rir: Optional[float] = Field(None, ge=0, le=10)  # Reps-in-reserve
    comment: Optional[str] = None


class WorkoutOut(_BaseOrmSchema, WorkoutIn):
    id: int
    created_at: datetime


# --------------------------------------------------------------------------- #
# Sleep log                                                                    #
# --------------------------------------------------------------------------- #


class SleepLogIn(BaseModel):
    user_id: int
    date: dt.date | None = Field(default_factory=dt.date.today)
    hours: float = Field(..., ge=0)
    quality: int = Field(..., ge=1, le=5)
    soreness: int = Field(..., ge=0, le=10)
    mood: int = Field(..., ge=0, le=10)
    hrv: Optional[int] = Field(None, ge=0)

    @field_validator("quality", "soreness", "mood", mode="before")
    @classmethod
    def _ensure_int(cls, v):
        # SQLite may return strings for ints—normalise.
        return int(v)


class SleepLogOut(_BaseOrmSchema, SleepLogIn):
    id: int
    created_at: datetime


# --------------------------------------------------------------------------- #
# Feedback                                                                     #
# --------------------------------------------------------------------------- #


class FeedbackHistoryIn(BaseModel):
    user_id: int
    source: Literal["llm", "rule"]
    payload: Dict[str, Any]
    latency_ms: int = Field(..., ge=0)


class FeedbackHistoryOut(_BaseOrmSchema, FeedbackHistoryIn):
    id: int
    created_at: datetime
