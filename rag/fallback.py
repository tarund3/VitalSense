"""
Conservative rule-based feedback engine used when the LLM is unavailable.
Outputs JSON that matches REQUIRED_JSON_SCHEMA (see rag/prompts.py).
All advice is general wellness guidance—no diagnoses or prescriptions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def _micro_plan_for_low_recovery() -> Dict[str, Any]:
    """Very light plan emphasising recovery and movement."""
    return {
        "days": [
            {
                "day": "Day 1",
                "blocks": [
                    {
                        "activity": "Gentle Mobility & Stretching",
                        "sets": 1,
                        "reps": "15-20 min",
                        "rir_or_rpe": "Very Easy",
                        "rest_sec": 30,
                    }
                ],
            },
            {
                "day": "Day 2",
                "blocks": [
                    {
                        "activity": "Brisk Walk / Light Bike",
                        "sets": 1,
                        "reps": "20-30 min",
                        "rir_or_rpe": "Easy",
                        "rest_sec": 30,
                    }
                ],
            },
        ]
    }


def _micro_plan_general() -> Dict[str, Any]:
    """Simple two-day beginner plan."""
    return {
        "days": [
            {
                "day": "Day 1",
                "blocks": [
                    {
                        "activity": "Body-weight Squat",
                        "sets": 2,
                        "reps": "10-12",
                        "rir_or_rpe": "3 RIR",
                        "rest_sec": 60,
                    },
                    {
                        "activity": "Push-up (knee if needed)",
                        "sets": 2,
                        "reps": "8-10",
                        "rir_or_rpe": "3 RIR",
                        "rest_sec": 60,
                    },
                ],
            },
            {
                "day": "Day 2",
                "blocks": [
                    {
                        "activity": "Walking Lunges",
                        "sets": 2,
                        "reps": "12-15 / leg",
                        "rir_or_rpe": "3 RIR",
                        "rest_sec": 60,
                    },
                    {
                        "activity": "Plank",
                        "sets": 2,
                        "reps": "30-45 s hold",
                        "rir_or_rpe": "N/A",
                        "rest_sec": 60,
                    },
                ],
            },
        ]
    }


def _contains(texts: List[str], keywords: List[str]) -> bool:
    combo = " ".join(texts).lower()
    return any(k in combo for k in keywords)


# --------------------------------------------------------------------------- #
# Main API                                                                    #
# --------------------------------------------------------------------------- #
def rule_based_feedback(
    user_profile: Dict[str, Any] | None = None,
    recent: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Generate safe, modest feedback when the LLM path is unavailable.
    `recent` can have:
        avg_sleep_hours: float
        avg_soreness: float (0-10)
        notes: List[str]
    """
    user_profile = user_profile or {}
    recent = recent or {}

    insights: List[str] = []
    risks: List[str] = []
    recovery: List[str] = []
    micro_plan: Dict[str, Any]

    sleep_h = recent.get("avg_sleep_hours")
    soreness = recent.get("avg_soreness")
    notes = recent.get("notes", [])

    # -------- Sleep-related ------------------------------------------------ #
    if sleep_h is not None and sleep_h < 6:
        insights.append(
            "Average sleep has been under 6 hours—prioritise rest to support recovery."
        )
        recovery.append(
            "Aim for an earlier bedtime and limit screens 1 h before sleep."
        )
        risks.append("Reduced sleep may impair recovery and performance.")
    else:
        recovery.append("Maintain consistent sleep schedule (7-9 h).")

    # -------- Soreness ----------------------------------------------------- #
    if soreness is not None and soreness >= 7:
        insights.append("High muscle soreness reported—body may need extra recovery.")
        micro_plan = _micro_plan_for_low_recovery()
        risks.append("Training hard while very sore can increase injury risk.")
        recovery.append("Include gentle mobility and light walking today.")
    else:
        micro_plan = _micro_plan_general()

    # -------- Nutrition / stress notes ------------------------------------ #
    if _contains(notes, ["low protein", "protein"]):
        insights.append("Protein intake noted as low.")
        recovery.append("Include lean protein sources at each meal.")
        risks.append("Insufficient protein can slow muscle repair.")
    if _contains(notes, ["travel", "jet lag", "stress"]):
        insights.append("Travel/stress detected—consider lighter sessions.")
        recovery.append("Use deep-breathing or short mindfulness breaks.")
        risks.append("Stress may impede recovery; adjust training volume.")

    # Fill minimum counts
    while len(insights) < 3:
        insights.append("Stay consistent and focus on proper technique.")
    risks = (risks + ["Monitor fatigue signals.", "Avoid sudden load increases."])[:2]
    recovery = (
        recovery
        + [
            "Hydrate regularly (~2–3 L water).",
            "Incorporate 5-10 min stretching daily.",
        ]
    )[:2]

    payload: Dict[str, Any] = {
        "insights": insights[:6],
        "micro_plan": micro_plan,
        "risks_to_watch": risks,
        "recovery_suggestions": recovery,
        "disclaimer": (
            "This information is for educational purposes only and is not a "
            "medical diagnosis or treatment plan."
        ),
    }
    return payload
