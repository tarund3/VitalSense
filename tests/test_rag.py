import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient

# ------------------------------------------------------------------ #
# Ensure an in-memory DB before backend import                       #
# ------------------------------------------------------------------ #
os.environ["VITALSENSE_DB_URL"] = "sqlite:///:memory:"

from backend import models, database  # noqa: E402
from rag.retriever import Retriever  # noqa: E402
from rag.coach import Coach, CoachConfig  # noqa: E402
from rag.safety import sanitize_feedback  # noqa: E402


# ------------------------------------------------------------------ #
# Fixtures                                                           #
# ------------------------------------------------------------------ #
@pytest.fixture(scope="session")
def tmp_faiss_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("faiss_data")


@pytest.fixture
def patched_retriever(monkeypatch, tmp_faiss_dir):
    """Retriever with cheap random embeddings (avoids heavy model)."""
    r = Retriever(base_dir=str(tmp_faiss_dir))

    def fake_embed(self, texts):
        return np.random.rand(len(texts), 384).astype("float32")

    monkeypatch.setattr(Retriever, "_embed_batch", fake_embed, raising=False)
    return r


@pytest.fixture
def session():
    # Tables already created in memory; just yield a session
    database.Base.metadata.create_all(database.engine)
    s = database.SessionLocal()
    yield s
    s.close()


# ------------------------------------------------------------------ #
# Tests: Retriever                                                   #
# ------------------------------------------------------------------ #
def test_retriever_add_and_search(patched_retriever: Retriever):
    patched_retriever.add_entry(
        user_id=1,
        text="I performed 3x10 squats yesterday and felt good.",
        source="workout",
        ts="2025-08-30T12:00:00Z",
    )
    hits = patched_retriever.retrieve(1, "squats", k=3)
    assert hits, "Expected at least one hit"
    assert hits[0]["source"] == "workout"


# ------------------------------------------------------------------ #
# Mock generator                                                     #
# ------------------------------------------------------------------ #
class _MockGenerator:
    def __init__(self, raise_error: bool = False):
        self.raise_error = raise_error

    def generate(self, *args, **kwargs) -> Dict[str, Any]:
        if self.raise_error:
            raise RuntimeError("Forced error")
        # Minimal valid schema
        return {
            "insights": ["Keep up the good work", "Focus on form", "Stay hydrated"],
            "micro_plan": {"days": []},
            "risks_to_watch": ["Overtraining", "Poor sleep"],
            "recovery_suggestions": ["7-9h sleep", "Mobility work"],
            "disclaimer": "Informational only",
        }


# ------------------------------------------------------------------ #
# Tests: Coach happy path & fallback                                 #
# ------------------------------------------------------------------ #
def _create_demo_user(session):
    """Insert a fresh user with a unique email to avoid UNIQUE collisions."""
    unique_email = f"demo_{uuid.uuid4().hex[:8]}@test.local"
    u = models.User(name="Demo", email=unique_email)
    session.add(u)
    session.commit()
    return u.id


def test_coach_happy_path(session, patched_retriever):
    uid = _create_demo_user(session)
    coach = Coach(
        retriever=patched_retriever,
        generator=_MockGenerator(),
        cfg=CoachConfig(k=2, days=1),
    )
    result = coach.generate_feedback(uid, query="Any tips?")
    assert result["source"] == "llm"
    assert "latency_ms" in result
    assert isinstance(result["insights"], list) and result["insights"]


def test_coach_fallback_path(session, patched_retriever):
    uid = _create_demo_user(session)
    coach = Coach(
        retriever=patched_retriever,
        generator=_MockGenerator(raise_error=True),
        cfg=CoachConfig(k=2, days=1),
    )
    result = coach.generate_feedback(uid, query=None)
    assert result["source"] == "rule"
    # Rule engine should still give disclaimer
    assert "informational" in result["disclaimer"].lower()


# ------------------------------------------------------------------ #
# Tests: sanitize_feedback clamps bad numbers                        #
# ------------------------------------------------------------------ #
def test_sanitize_feedback_clamps_and_disclaimer():
    bad_payload = {
        "insights": ["diagnosis: you need ibuprofen"],
        "micro_plan": {
            "days": [
                {
                    "day": "Day 1",
                    "blocks": [
                        {
                            "activity": "Heavy Deadlift",
                            "sets": 50,
                            "reps": "5",
                            "rir_or_rpe": "0 RIR",
                            "rest_sec": 999,
                        }
                    ],
                }
            ]
        },
        "risks_to_watch": [],
        "recovery_suggestions": [],
        "disclaimer": "",
    }
    safe = sanitize_feedback(bad_payload)
    blk = safe["micro_plan"]["days"][0]["blocks"][0]
    assert blk["sets"] <= 10
    assert blk["rest_sec"] <= 180
    assert "educational purposes" in safe["disclaimer"].lower()
