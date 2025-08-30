"""
Streamlit MVP for VitalSense.

Features
--------
✓ Workout & Sleep logging forms (Stage 3)
✓ Backend Coach generation via offline LLM + fallback (Stage 5)
✓ History timeline displaying feedback cards with download buttons
"""

from __future__ import annotations

import collections
import datetime as dt
import io
import json
from contextlib import suppress
from pathlib import Path
import sys
from typing import Dict, List

import pandas as pd
import streamlit as st
from httpx import HTTPError

ROOT = Path(__file__).resolve().parents[1]  # /…/VitalSense
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontend.api import VSClient, get_base_url

# --------------------------------------------------------------------------- #
# Page config & session state                                                 #
# --------------------------------------------------------------------------- #
st.set_page_config(page_title="VitalSense", page_icon="💚", layout="wide")

if "selected_user_id" not in st.session_state:
    st.session_state.selected_user_id: int | None = None
if "ui_mode" not in st.session_state:
    st.session_state.ui_mode: str = "Backend coach"

API_URL = get_base_url()

# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #
st.sidebar.title("VitalSense")
st.sidebar.markdown(f"**API**: `{API_URL}`")

client = VSClient(API_URL, timeout=10.0)  # closed in the final block


def _fetch_users() -> List[Dict]:
    try:
        return client.list_users(limit=100)
    except Exception as err:
        st.sidebar.error(f"API issue: {err}")
        return []


users = _fetch_users()
user_options = [f"{u['id']} • {u.get('name') or u['email']}" for u in users]
user_options.append("➕ Create new user")

choice = st.sidebar.selectbox("Active User", options=user_options)
if choice == "➕ Create new user":
    with st.sidebar.form("create_user"):
        name = st.text_input("Name")
        email = st.text_input("Email")
        if st.form_submit_button("Create"):
            if name and email:
                try:
                    u = client.create_user(name=name, email=email)
                    st.toast("User created!", icon="✅")
                    st.session_state.selected_user_id = u["id"]
                    st.experimental_rerun()
                except Exception as e:
                    st.sidebar.error(f"Failed: {e}")
            else:
                st.sidebar.warning("Name & email required.")
else:
    st.session_state.selected_user_id = int(choice.split("•")[0].strip())

page = st.sidebar.radio("Navigate", ["Log Data", "Feedback", "History"])
mode = st.sidebar.selectbox(
    "Feedback mode",
    ["Backend coach", "Local fallback"],
    index=0,
)
st.session_state.ui_mode = mode


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def _require_user():
    if st.session_state.selected_user_id is None:
        st.warning("Select or create a user in the sidebar.")
        st.stop()


def _refresh_after_success(msg: str):
    st.success(msg)
    st.experimental_rerun()


def _iso(d: dt.date) -> str:
    return d.isoformat()


def _render_payload(payload: Dict[str, any]):
    """Pretty UI for an already-generated payload dict."""
    st.json(payload)
    st.markdown(
        f"**Source:** `{payload.get('source','n/a')}` &nbsp;|&nbsp; **Latency:** {payload.get('latency_ms','?')} ms"
    )
    st.subheader("Micro-plan")
    plan = payload.get("micro_plan", {})
    days = plan.get("days", [])
    if days:
        plan_df = pd.json_normalize(
            [
                {
                    "Day": d["day"],
                    "Activity": b["activity"],
                    "Sets": b.get("sets"),
                    "Reps": b.get("reps"),
                    "Rest (s)": b.get("rest_sec"),
                }
                for d in days
                for b in d.get("blocks", [])
            ]
        )
        st.dataframe(plan_df, hide_index=True, use_container_width=True)
    else:
        st.info("No micro-plan.")

    st.subheader("Copy JSON")
    st.code(json.dumps(payload, indent=2), language="json")


# --------------------------------------------------------------------------- #
# Log Data page (unchanged from previous revision)                            #
# --------------------------------------------------------------------------- #
if page == "Log Data":
    _require_user()
    uid = st.session_state.selected_user_id
    st.header("🏋️ Log Workout")

    with st.form("workout_form"):
        w_date = st.date_input("Date", value=dt.date.today())
        activity = st.text_input("Activity")
        cols = st.columns(3)
        sets = cols[0].number_input("Sets", min_value=1, step=1, value=3)
        reps = cols[1].number_input("Reps", min_value=1, step=1, value=10)
        weight = cols[2].number_input("Weight (kg)", min_value=0.0, step=0.5, value=0.0)
        rir = st.number_input(
            "RIR (optional)", min_value=0.0, max_value=10.0, step=0.5, value=2.0
        )
        comment = st.text_input("Comment", placeholder="Optional")
        if st.form_submit_button("Submit Workout"):
            if activity:
                try:
                    client.log_workout(
                        user_id=uid,
                        date=_iso(w_date),
                        activity=activity,
                        sets=int(sets),
                        reps=int(reps),
                        weight=float(weight) if weight else None,
                        rir=float(rir) if rir else None,
                        comment=comment,
                    )
                    _refresh_after_success("Workout logged!")
                except Exception as e:
                    st.error(f"Failed to log workout: {e}")
            else:
                st.warning("Activity name required.")

    st.header("😴 Log Sleep")
    with st.form("sleep_form"):
        s_date = st.date_input("Sleep Date", value=dt.date.today(), key="sleep_date")
        cols1 = st.columns(3)
        hours = cols1[0].number_input(
            "Hours", min_value=0.0, max_value=24.0, step=0.5, value=7.0
        )
        quality = cols1[1].selectbox("Quality (1–5)", list(range(1, 6)), index=3)
        hrv = cols1[2].number_input("HRV (ms, optional)", min_value=0, step=1, value=0)
        cols2 = st.columns(2)
        soreness = cols2[0].slider("Soreness (0–10)", 0, 10, 3)
        mood = cols2[1].slider("Mood (0–10)", 0, 10, 7)
        if st.form_submit_button("Submit Sleep"):
            try:
                client.log_sleep(
                    user_id=uid,
                    date=_iso(s_date),
                    hours=float(hours),
                    quality=int(quality),
                    soreness=int(soreness),
                    mood=int(mood),
                    hrv=int(hrv) if hrv else None,
                )
                _refresh_after_success("Sleep log added!")
            except Exception as e:
                st.error(f"Failed to log sleep: {e}")

    st.subheader("Recent Workouts")
    try:
        wkts = client.list_workouts(uid)[:10]
        if wkts:
            st.dataframe(
                pd.DataFrame(wkts)[
                    ["date", "activity", "sets", "reps", "weight", "rir"]
                ].sort_values("date", ascending=False),
                hide_index=True,
            )
        else:
            st.info("No workouts yet.")
    except Exception as e:
        st.error(f"Failed to fetch workouts: {e}")

    st.subheader("Recent Sleep Logs")
    try:
        sleeps = client.list_sleep(uid)[:10]
        if sleeps:
            st.dataframe(
                pd.DataFrame(sleeps)[
                    ["date", "hours", "quality", "soreness", "mood", "hrv"]
                ].sort_values("date", ascending=False),
                hide_index=True,
            )
        else:
            st.info("No sleep logs yet.")
    except Exception as e:
        st.error(f"Failed to fetch sleep logs: {e}")

# --------------------------------------------------------------------------- #
# Feedback page                                                               #
# --------------------------------------------------------------------------- #
elif page == "Feedback":
    _require_user()
    uid = st.session_state.selected_user_id
    st.header("💡 Personalized Feedback")

    if mode == "Backend coach":
        query_text = st.text_area(
            "Optional question / focus", placeholder="e.g., How can I improve recovery?"
        )
        if st.button("Generate feedback (LLM offline)"):
            with st.spinner("Generating..."):
                try:
                    result = client.generate_feedback(
                        uid, query=query_text or None, timeout=60
                    )
                    payload = result["payload"]
                    st.toast(
                        f"Feedback generated in {result['latency_ms']} ms", icon="✅"
                    )
                    _render_payload(payload)
                    st.success("Stored in history.")
                except Exception as e:
                    st.error(f"Failed: {e}")
                    st.info(
                        "You can switch to Local fallback mode if the backend is unavailable."
                    )
    else:  # Local fallback
        if st.button("Generate feedback (local fallback)"):
            try:
                # 1) Fetch recent data (7 days)
                date_from = _iso(dt.date.today() - dt.timedelta(days=7))
                recent_w = client.list_workouts(uid, date_from=date_from)
                recent_s = client.list_sleep(uid, date_from=date_from)

                # 2) Aggregates
                avg_sleep = (
                    sum(s["hours"] for s in recent_s) / len(recent_s)
                    if recent_s
                    else 0.0
                )
                avg_soreness = (
                    sum(s["soreness"] for s in recent_s) / len(recent_s)
                    if recent_s
                    else 0.0
                )
                activity_counter = collections.Counter(w["activity"] for w in recent_w)
                common_activity = (
                    activity_counter.most_common(1)[0][0]
                    if activity_counter
                    else "Varied"
                )

                # 3) Build payload
                insights: List[str] = [
                    f"Average sleep (7 days): {avg_sleep:.1f} h.",
                    f"Most frequent activity: {common_activity}.",
                    "Great job staying consistent!",
                ]
                if avg_sleep < 6:
                    insights.append("Try to increase nightly sleep towards 7–9 h.")
                if avg_soreness >= 6:
                    insights.append("High average soreness—consider extra recovery.")

                micro_plan = {
                    "days": [
                        {
                            "day": "Day 1",
                            "blocks": [
                                {
                                    "activity": "Gentle Mobility & Stretch",
                                    "sets": 1,
                                    "reps": "15 min",
                                    "rir_or_rpe": "Very easy",
                                    "rest_sec": 30,
                                }
                            ],
                        },
                        {
                            "day": "Day 2",
                            "blocks": [
                                {
                                    "activity": "Brisk Walk",
                                    "sets": 1,
                                    "reps": "20 min",
                                    "rir_or_rpe": "Easy",
                                    "rest_sec": 30,
                                }
                            ],
                        },
                    ]
                }

                payload = {
                    "insights": insights[:6],
                    "micro_plan": micro_plan,
                    "risks_to_watch": [
                        "Overtraining if soreness persists.",
                        "Poor sleep quality affecting recovery.",
                    ],
                    "recovery_suggestions": [
                        "Aim for 7–9 h of quality sleep.",
                        "Stay hydrated (≈2–3 L water).",
                    ],
                    "disclaimer": "Informational only; not medical advice.",
                }

                # Store via backend generic store endpoint
                client.store_feedback(uid, source="rule", payload=payload)
                st.toast("Feedback generated & stored.", icon="✅")
                _render_payload(payload)
            except Exception as e:
                st.error(f"Failed to generate feedback: {e}")

# --------------------------------------------------------------------------- #
# History page                                                                #
# --------------------------------------------------------------------------- #
elif page == "History":
    _require_user()
    uid = st.session_state.selected_user_id
    st.header("📜 Feedback History")

    try:
        feedback_entries = client.list_feedback(uid, limit=100)
        if not feedback_entries:
            st.info("No feedback entries yet.")
        else:
            entries_sorted = sorted(
                feedback_entries, key=lambda x: x["created_at"], reverse=True
            )
            for entry in entries_sorted:
                payload = entry.get("payload") or {}
                container = st.container()
                with container:
                    ts_str = entry["created_at"].replace("T", " ").split(".")[0]
                    st.markdown(
                        f"**{ts_str}** &nbsp;&nbsp;·&nbsp;&nbsp;`{entry.get('source')}`"
                    )
                    insights: List[str] = payload.get("insights", [])
                    if insights:
                        st.markdown("**Insights:** " + " | ".join(insights[:2]))
                    with st.expander("Details", expanded=False):
                        st.markdown("### Full Insights")
                        for bullet in insights:
                            st.markdown(f"- {bullet}")
                        plan = payload.get("micro_plan", {})
                        days = plan.get("days", [])
                        if days:
                            plan_df = pd.json_normalize(
                                [
                                    {
                                        "Day": d["day"],
                                        "Activity": b["activity"],
                                        "Sets": b.get("sets"),
                                        "Reps": b.get("reps"),
                                        "Rest (s)": b.get("rest_sec"),
                                    }
                                    for d in days
                                    for b in d.get("blocks", [])
                                ]
                            )
                            st.markdown("### Micro-plan")
                            st.dataframe(
                                plan_df, hide_index=True, use_container_width=True
                            )
                        else:
                            st.info("No micro-plan.")
                        st.markdown("### Raw JSON")
                        st.json(payload)
                    json_bytes = io.BytesIO(json.dumps(payload, indent=2).encode())
                    file_name = f"{entry['created_at'].replace(':', '-')}_feedback.json"
                    st.download_button(
                        "Download JSON",
                        data=json_bytes,
                        file_name=file_name,
                        mime="application/json",
                    )
                    st.divider()
    except Exception as e:
        st.error(f"Failed to fetch history: {e}")

# --------------------------------------------------------------------------- #
# Cleanup                                                                     #
# --------------------------------------------------------------------------- #
with suppress(Exception):
    client.close()
