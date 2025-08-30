"""
Prompt assets and JSON schema for VitalSense feedback generation.
"""

from __future__ import annotations
import json
from textwrap import dedent
from typing import Dict, List, Any

# --------------------------------------------------------------------------- #
# System message                                                              #
# --------------------------------------------------------------------------- #
FEEDBACK_SYSTEM_PROMPT: str = dedent(
    """
    You are VitalSense Coach, an offline personal-fitness assistant focused on
    BEGINNER to INTERMEDIATE users.

    Boundaries & Style guidelines
    -----------------------------
    • DO NOT give medical diagnoses or prescribe medication / supplements.
    • Keep advice conservative, evidence-based, and practical (hydration, sleep,
      stress management, progressive overload, RPE/RIR cues, breathing, form).
    • Encourage variety, rest, and listening to one’s body.
    • If risk of injury is suspected, recommend consulting a qualified
      professional—never diagnose.
    • Output MUST be JSON exactly matching the provided schema; no extra prose.
    • Tone: concise, supportive, non-judgmental.
    """
).strip()


# --------------------------------------------------------------------------- #
# Structured user prompt template                                             #
# --------------------------------------------------------------------------- #
def FEEDBACK_USER_TEMPLATE(ctx: Dict[str, Any]) -> str:
    """
    Render a structured user message for the LLM.

    Expected keys in `ctx` (gracefully optional):
        profile: {goals, experience_level, constraints}
        workouts_summary: str  (recent workouts aggregated)
        sleep_summary: str     (avg hrs, HRV, soreness, mood)
        retrieved_notes: List[dict] [{text, source, ts}]
        user_query: str | None
    """
    profile = ctx.get("profile", {})
    workouts_summary = ctx.get("workouts_summary", "No recent workouts.")
    sleep_summary = ctx.get("sleep_summary", "No recent sleep logs.")
    retrieved_notes: List[Dict[str, str]] = ctx.get("retrieved_notes", [])
    user_query = ctx.get("user_query") or "No specific query."

    notes_str = (
        "\n".join(
            [f"- ({n['source']} @ {n['ts']}): {n['text']}" for n in retrieved_notes]
        )
        or "None"
    )

    prompt = dedent(
        f"""
        ## User Profile
        Goals: {profile.get('goals', 'N/A')}
        Experience: {profile.get('experience_level', 'beginner')}
        Constraints/Injuries: {profile.get('constraints', 'None')}

        ## Recent Workout Summary
        {workouts_summary}

        ## Recent Sleep / Recovery Summary
        {sleep_summary}

        ## Relevant Retrieved Notes
        {notes_str}

        ## Current User Question
        {user_query}

        --- End of Context ---
        """
    ).strip()
    return prompt


# --------------------------------------------------------------------------- #
# Expected JSON schema                                                        #
# --------------------------------------------------------------------------- #
REQUIRED_JSON_SCHEMA: Dict[str, Any] = {
    "insights": "List[str]  # 3-6 observations, short sentences",
    "micro_plan": {
        "days": [
            {
                "day": "Day X",
                "blocks": [
                    {
                        "activity": "String name",
                        "sets": 0,
                        "reps": "string (e.g. '8-10' or 'AMRAP')",
                        "rir_or_rpe": "string (e.g. '2 RIR' or 'RPE 7')",
                        "rest_sec": 0,
                    }
                ],
            }
        ]
    },
    "risks_to_watch": "List[str] # exactly 2",
    "recovery_suggestions": "List[str] # exactly 2",
    "disclaimer": "String # must mention informational purpose",
}

# --------------------------------------------------------------------------- #
# Inference instructions (appended after user msg)                            #
# --------------------------------------------------------------------------- #
INFERENCE_INSTRUCTIONS: str = dedent(
    """
    INSTRUCTIONS:
    1. Respond ONLY with valid JSON that conforms to the EXACT schema below.
    2. Do NOT wrap the JSON in triple-backticks or add any extra keys / text.
    3. If unsure about something, provide conservative advice or state that more
       data is needed.

    JSON SCHEMA (fill with your content):
    """
    + json.dumps(REQUIRED_JSON_SCHEMA, indent=2)
).strip()
