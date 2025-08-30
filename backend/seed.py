"""
Quick-start seed script.  Safe to run multiple times—records are inserted
only if they do not already exist.

Run with:
    python -m backend.seed
"""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import ExperienceLevel, FeedbackHistory, SleepLog, User, Workout


def _seed() -> None:
    db: Session = SessionLocal()

    # --------------------------------------------------------------------- #
    # 1. Demo user                                                          #
    # --------------------------------------------------------------------- #
    demo_email = "demo@vitalsense.dev"
    user: User | None = db.query(User).filter(User.email == demo_email).first()

    if user is None:
        user = User(
            name="Demo User",
            email=demo_email,
            goals="Feel better & move more.",
            experience_level=ExperienceLevel.beginner,
            equipment="Dumbbells, Resistance Bands",
            sleep_target_hours=7.5,
            nutrition_style="Balanced",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    # --------------------------------------------------------------------- #
    # 2. Workouts (last 3 days)                                             #
    # --------------------------------------------------------------------- #
    workout_templates = [
        ("Bench Press", 3, 8, 60.0, 2.0),
        ("Squat", 4, 6, 80.0, 1.0),
        ("Pull-ups", 3, 10, 0.0, None),
    ]

    for idx, (activity, sets, reps, weight, rir) in enumerate(workout_templates):
        w_date = date.today() - timedelta(days=idx)
        exists = (
            db.query(Workout)
            .filter(
                Workout.user_id == user.id,
                Workout.date == w_date,
                Workout.activity == activity,
            )
            .first()
        )
        if not exists:
            db.add(
                Workout(
                    user_id=user.id,
                    date=w_date,
                    activity=activity,
                    sets=sets,
                    reps=reps,
                    weight=weight,
                    rir=rir,
                    comment="Seed data",
                )
            )

    # --------------------------------------------------------------------- #
    # 3. Sleep logs                                                         #
    # --------------------------------------------------------------------- #
    sleep_templates = [
        (date.today(), 7.5, 4, 2, 8),
        (date.today() - timedelta(days=1), 6.0, 3, 4, 6),
    ]
    for s_date, hours, quality, soreness, mood in sleep_templates:
        exists = (
            db.query(SleepLog)
            .filter(SleepLog.user_id == user.id, SleepLog.date == s_date)
            .first()
        )
        if not exists:
            db.add(
                SleepLog(
                    user_id=user.id,
                    date=s_date,
                    hours=hours,
                    quality=quality,
                    soreness=soreness,
                    mood=mood,
                )
            )

    # --------------------------------------------------------------------- #
    # 4. Demo feedback                                                      #
    # --------------------------------------------------------------------- #
    if not db.query(FeedbackHistory).filter(FeedbackHistory.user_id == user.id).first():
        db.add(
            FeedbackHistory(
                user_id=user.id,
                source="rule",
                payload={"msg": "Welcome to VitalSense!"},
                latency_ms=1,
            )
        )

    db.commit()
    db.close()
    print("✅  Seed complete.")


if __name__ == "__main__":  # pragma: no cover
    _seed()
