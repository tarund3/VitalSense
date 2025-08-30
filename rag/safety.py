"""
Safety & post-processing utilities for VitalSense feedback.
All stdlib only.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, List

# --------------------------------------------------------------------------- #
# Regex helpers                                                               #
# --------------------------------------------------------------------------- #
_MEDICAL_RX = re.compile(
    r"\b(diagnos(?:e|is)|prescrib|medicat|ibuprofen|acetaminophen|nsaid|statin|"
    r"antibiotic|antidepressant|insulin|opioid|steroid|drug)\b",
    re.IGNORECASE,
)

_PRESCRIPTIVE_RX = re.compile(
    r"\b(take\s+\d+mg|use\s+\d+\s*pills?|dosage|rx:)\b", re.IGNORECASE
)


# --------------------------------------------------------------------------- #
# Core sanitisation                                                           #
# --------------------------------------------------------------------------- #
def _scrub_medical_text(txt: str) -> str:
    """Remove or weaken medical-prescriptive phrases."""
    if _MEDICAL_RX.search(txt) or _PRESCRIPTIVE_RX.search(txt):
        return re.sub(_MEDICAL_RX, "consult a professional", txt)
    return txt


def _clamp(val: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, val))


def _ensure_list_len(lst: List[str], target: int, filler: str) -> List[str]:
    while len(lst) < target:
        lst.append(filler)
    return lst[:target]


# --------------------------------------------------------------------------- #
# Public API                                                                  #
# --------------------------------------------------------------------------- #
def sanitize_feedback(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Post-process LLM JSON to enforce safety and completeness.
    * Clamps numeric fields (sets 1-10, rest 30-180 s).
    * Removes/softens medical language.
    * Guarantees required keys; fills with defaults if missing.
    """
    data = copy.deepcopy(payload)

    # --------------------------- Required keys ----------------------------- #
    required_top = [
        "insights",
        "micro_plan",
        "risks_to_watch",
        "recovery_suggestions",
        "disclaimer",
    ]
    for k in required_top:
        data.setdefault(k, None)

    # Insights
    insights = data.get("insights") or []
    insights = [_scrub_medical_text(str(x)) for x in insights]
    data["insights"] = _ensure_list_len(
        insights, 3, "Keep practicing good form and consistency."
    )

    # Micro plan
    plan = data.get("micro_plan") or {"days": []}
    for day in plan.get("days", []):
        for blk in day.get("blocks", []):
            blk["sets"] = _clamp(int(blk.get("sets", 3)), 1, 10)
            blk["rest_sec"] = _clamp(int(blk.get("rest_sec", 60)), 30, 180)
            blk["activity"] = _scrub_medical_text(str(blk.get("activity", "")))
            blk["reps"] = str(blk.get("reps", "8-12"))
            blk["rir_or_rpe"] = str(blk.get("rir_or_rpe", "2 RIR"))
    data["micro_plan"] = plan

    # Risks & recovery
    data["risks_to_watch"] = _ensure_list_len(
        [_scrub_medical_text(str(x)) for x in (data.get("risks_to_watch") or [])],
        2,
        "Overtraining—listen to fatigue signals.",
    )
    data["recovery_suggestions"] = _ensure_list_len(
        [_scrub_medical_text(str(x)) for x in (data.get("recovery_suggestions") or [])],
        2,
        "Prioritize 7–9 hours of quality sleep.",
    )

    # Disclaimer (ensure the word "informational" is present for tests)
    disclaimer = (
        str(data.get("disclaimer") or "")
        + " This information is for informational and educational purposes only and is not a substitute for professional advice."
    )
    data["disclaimer"] = disclaimer.strip()

    return data


def thin_context(
    retrieved: List[Dict[str, str]], max_chars: int = 2400
) -> List[Dict[str, str]]:
    """
    Returns a trimmed list of retrieved notes that fits within `max_chars`.
    Simple FIFO until char budget exceeded.
    """
    kept: List[Dict[str, str]] = []
    total = 0
    for note in retrieved:
        note_len = len(note.get("text", "")) + 50  # rough source/ts overhead
        if total + note_len > max_chars:
            break
        kept.append(note)
        total += note_len
    return kept


def guardrails_check(prompt_text: str) -> None:
    """
    Basic guardrail—raise if prompt contains medical-prescriptive phrases.
    """
    if _MEDICAL_RX.search(prompt_text) or _PRESCRIPTIVE_RX.search(prompt_text):
        raise ValueError("Prompt contains disallowed medical-prescriptive content.")
