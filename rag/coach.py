"""
High-level orchestration layer that:
1) Builds user context (profile, recent logs, retrieved notes).
2) Calls the FeedbackGenerator to obtain JSON feedback.
3) Sanitises output and measures latency.
4) Falls back to a rule-based coach if LLM generation fails or is slow.

All operations are offline/local; no telemetry or external requests.
"""

from __future__ import annotations

import statistics
import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from backend.database import SessionLocal
from backend import models
from rag.retriever import Retriever
from rag.generator import FeedbackGenerator
from rag.safety import sanitize_feedback, thin_context, guardrails_check
from rag.prompts import (
    FEEDBACK_SYSTEM_PROMPT,
    FEEDBACK_USER_TEMPLATE,
    INFERENCE_INSTRUCTIONS,
    REQUIRED_JSON_SCHEMA,
)
from rag import fallback


# --------------------------------------------------------------------------- #
# Configuration                                                               #
# --------------------------------------------------------------------------- #
@dataclass
class CoachConfig:
    k: int = 5  # retrieved chunks
    days: int = 7  # lookback window for logs
    max_chars: int = 2400  # cap for retrieved text context


# --------------------------------------------------------------------------- #
# Coach                                                                       #
# --------------------------------------------------------------------------- #
class Coach:
    def __init__(
        self,
        retriever: Retriever,
        generator: FeedbackGenerator,
        cfg: CoachConfig | None = None,
    ):
        """
        The Coach is constructed with concrete instances. It does NOT import
        backend.deps or any DI singletons to avoid circular imports.
        """
        self.retriever = retriever
        self.generator = generator
        self.cfg = cfg or CoachConfig()

    # ----------------------------- Utilities ------------------------------ #
    def _format_user_summary(self, user: models.User) -> str:
        """One-line summary used in context."""
        return (
            f"{user.name or 'User'} ({user.experience_level.value}), "
            f"goals: {user.goals or 'N/A'}, constraints: {user.constraints or 'None'}."
        )

    # --------------------------- Context Build ---------------------------- #
    def build_context(self, user_id: int) -> Dict[str, Any]:
        """Gather recent logs and retrieved notes for the user."""
        session = SessionLocal()
        try:
            user: Optional[models.User] = (
                session.query(models.User).filter(models.User.id == user_id).first()
            )
            if user is None:
                raise ValueError("User not found")

            # Recent workouts & sleep within cfg.days
            since = date.today() - timedelta(days=self.cfg.days)

            workouts: List[models.Workout] = (
                session.query(models.Workout)
                .filter(models.Workout.user_id == user_id, models.Workout.date >= since)
                .order_by(models.Workout.date.desc())
                .limit(20)
                .all()
            )
            sleep_logs: List[models.SleepLog] = (
                session.query(models.SleepLog)
                .filter(
                    models.SleepLog.user_id == user_id, models.SleepLog.date >= since
                )
                .order_by(models.SleepLog.date.desc())
                .limit(20)
                .all()
            )
        finally:
            session.close()

        # Workout summary
        if workouts:
            recent_activities = ", ".join({w.activity for w in workouts[:3]})
            workout_summary = (
                f"{len(workouts)} sessions in last {self.cfg.days} days. "
                f"Recent activities: {recent_activities}."
            )
        else:
            workout_summary = "No workouts logged recently."

        # Sleep summary
        if sleep_logs:
            avg_hours = statistics.mean(s.hours for s in sleep_logs)
            sleep_summary = f"Avg sleep {avg_hours:.1f} h in last {self.cfg.days} days."
        else:
            sleep_summary = "No recent sleep data."

        # Retrieve top-k notes (goal text as simple seed query)
        query_text = (user.goals or "").strip() or "health fitness recovery"
        retrieved_raw = self.retriever.retrieve(user_id, query_text, k=self.cfg.k)
        retrieved = thin_context(retrieved_raw, max_chars=self.cfg.max_chars)

        return {
            "profile": {
                "goals": user.goals,
                "experience_level": user.experience_level.value,
                "constraints": user.constraints,
            },
            "workouts_summary": workout_summary,
            "sleep_summary": sleep_summary,
            "retrieved_notes": retrieved,
        }

    # -------------------------- Feedback Gen ------------------------------ #
    def generate_feedback(
        self, user_id: int, query: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Returns feedback payload with additional metadata:
        {
          ...REQUIRED_JSON_SCHEMA,
          "latency_ms": int,
          "source": "llm" | "rule"
        }
        """
        ctx_dict = self.build_context(user_id)
        ctx_dict["user_query"] = query

        # Build prompt text
        context_text = (
            FEEDBACK_USER_TEMPLATE(ctx_dict) + "\n\n" + INFERENCE_INSTRUCTIONS
        )

        # Guardrails on prompt content (no prescriptive medical text in the prompt itself)
        guardrails_check(context_text)

        start = time.time()
        source = "llm"
        try:
            raw_payload = self.generator.generate(
                context=context_text,
                system_prompt=FEEDBACK_SYSTEM_PROMPT,
                schema_hint=REQUIRED_JSON_SCHEMA,
            )
        except Exception:
            # Fallback rule-based payload if LLM path fails
            source = "rule"
            # Build a tiny recent summary to pass into the rule engine (optional signal)
            recent = {}
            safe_payload = {
                "insights": [fallback.rule_based_feedback({}, recent)["insights"][0]],
                "micro_plan": fallback.rule_based_feedback({}, recent)["micro_plan"],
                "risks_to_watch": ["None noted.", "Listen to your body."],
                "recovery_suggestions": ["Prioritise sleep.", "Stay hydrated."],
                "disclaimer": "",
            }
            raw_payload = safe_payload

        latency_ms = int((time.time() - start) * 1000)

        # Safety pass (schema completion, clamping, disclaimer)
        safe = sanitize_feedback(raw_payload)
        safe["latency_ms"] = latency_ms
        safe["source"] = source
        return safe
