"""
SQLAlchemy ORM models for VitalSense v0.1 (offline MVP).

⚠️  IMPORTANT: The domain is intentionally minimal—no PHI, no medical advice.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum as PgEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, relationship

from .database import Base


# --------------------------------------------------------------------------- #
# Helper enum                                                                 #
# --------------------------------------------------------------------------- #
class ExperienceLevel(Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


# --------------------------------------------------------------------------- #
# Core entities                                                               #
# --------------------------------------------------------------------------- #
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = Column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = Column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    name: Mapped[Optional[str]] = Column(String(120), nullable=True)
    email: Mapped[str] = Column(String(320), nullable=False, unique=True, index=True)

    goals: Mapped[Optional[str]] = Column(Text, default=None)
    experience_level: Mapped[ExperienceLevel] = Column(
        PgEnum(ExperienceLevel, name="experience_enum"),
        default=ExperienceLevel.beginner,
        nullable=False,
    )
    equipment: Mapped[Optional[str]] = Column(Text, default=None)
    sleep_target_hours: Mapped[Optional[float]] = Column(Float, default=None)
    nutrition_style: Mapped[Optional[str]] = Column(Text, default=None)
    constraints: Mapped[Optional[str]] = Column(Text, default=None)

    # Relationships
    workouts: Mapped[List["Workout"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    sleep_logs: Mapped[List["SleepLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    feedback: Mapped[List["FeedbackHistory"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )


class Workout(Base):
    __tablename__ = "workouts"

    id: Mapped[int] = Column(Integer, primary_key=True)
    user_id: Mapped[int] = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    date: Mapped[date] = Column(Date, default=date.today, nullable=False)
    activity: Mapped[str] = Column(Text, nullable=False)

    sets: Mapped[int] = Column(Integer, nullable=False)
    reps: Mapped[int] = Column(Integer, nullable=False)
    weight: Mapped[float] = Column(Float, nullable=False)
    rir: Mapped[Optional[float]] = Column(Float, nullable=True)  # Reps-in-reserve
    comment: Mapped[Optional[str]] = Column(Text, default=None)

    created_at: Mapped[datetime] = Column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint("sets >= 0", name="ck_workout_sets_nonneg"),
        CheckConstraint("reps >= 0", name="ck_workout_reps_nonneg"),
        CheckConstraint("weight >= 0", name="ck_workout_weight_nonneg"),
    )

    user: Mapped["User"] = relationship(back_populates="workouts")


class SleepLog(Base):
    __tablename__ = "sleep_logs"

    id: Mapped[int] = Column(Integer, primary_key=True)
    user_id: Mapped[int] = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    date: Mapped[date] = Column(Date, default=date.today, nullable=False)
    hours: Mapped[float] = Column(Float, nullable=False)
    quality: Mapped[int] = Column(Integer, nullable=False)  # 1-5
    soreness: Mapped[int] = Column(Integer, nullable=False)  # 0-10
    mood: Mapped[int] = Column(Integer, nullable=False)  # 0-10
    hrv: Mapped[Optional[int]] = Column(Integer, nullable=True)

    created_at: Mapped[datetime] = Column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint("quality BETWEEN 1 AND 5", name="ck_sleep_quality_range"),
        CheckConstraint("soreness BETWEEN 0 AND 10", name="ck_sleep_soreness_range"),
        CheckConstraint("mood BETWEEN 0 AND 10", name="ck_sleep_mood_range"),
    )

    user: Mapped["User"] = relationship(back_populates="sleep_logs")


class FeedbackHistory(Base):
    __tablename__ = "feedback_history"

    id: Mapped[int] = Column(Integer, primary_key=True)
    user_id: Mapped[int] = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    created_at: Mapped[datetime] = Column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    source: Mapped[str] = Column(String(10), nullable=False)  # "llm" | "rule"
    payload: Mapped[dict] = Column(JSON, nullable=False)
    latency_ms: Mapped[int] = Column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("latency_ms >= 0", name="ck_feedback_latency_nonneg"),
    )

    user: Mapped["User"] = relationship(back_populates="feedback")
