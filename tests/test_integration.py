import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

# ----------------------------------------------------------------------------
# Ensure in-memory DB before backend import
# ----------------------------------------------------------------------------
os.environ["VITALSENSE_DB_URL"] = "sqlite:///:memory:"

from backend.main import create_app  # noqa: E402
from backend import database, models  # noqa: E402
from backend.deps import get_coach  # noqa: E402
from rag.coach import Coach  # noqa: E402


# ----------------------------------------------------------------------------
# Dummy implementations to avoid heavy model loading
# ----------------------------------------------------------------------------
class DummyRetriever:
    def retrieve(self, user_id: int, query: str, k: int = 5):
        return []  # no notes needed


class MockGenerator:
    def generate(self, *args, **kwargs):
        return {
            "insights": ["I1", "I2", "I3"],
            "micro_plan": {"days": []},
            "risks_to_watch": ["R1", "R2"],
            "recovery_suggestions": ["S1", "S2"],
            "disclaimer": "test",
            "latency_ms": 1,
            "source": "llm",
        }


@pytest.fixture
def app():
    app = create_app()
    # override Coach singleton to use lightweight components
    dummy_coach = Coach(retriever=DummyRetriever(), generator=MockGenerator())
    app.dependency_overrides[get_coach] = lambda: dummy_coach

    # Recreate tables for fresh in-memory DB
    database.Base.metadata.create_all(database.engine)
    yield app
    app.dependency_overrides.clear()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


# ----------------------------------------------------------------------------
# Integration test
# ----------------------------------------------------------------------------
def test_generate_feedback_endpoint(client):
    # Create user
    resp = client.post("/api/v1/users", json={"name": "T", "email": "t@test.local"})
    assert resp.status_code == 201
    user_id = resp.json()["id"]

    # Call generate-feedback
    resp = client.post(
        f"/api/v1/users/{user_id}/generate-feedback", json={"query": "tips"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["payload"]["insights"]) >= 3

    # Verify persistence
    session = database.SessionLocal()
    count = (
        session.query(models.FeedbackHistory)
        .filter(models.FeedbackHistory.user_id == user_id)
        .count()
    )
    session.close()
    assert count == 1
