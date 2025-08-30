import uuid
from datetime import date

import httpx
import pytest
from fastapi import status

from backend.main import app


@pytest.fixture
async def client():
    async with httpx.AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_full_crud_flow(client):
    # ------------------------------------------------------------------ #
    # 1. Create user                                                     #
    # ------------------------------------------------------------------ #
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    user_payload = {"name": "Testy", "email": email}
    r = await client.post("/api/v1/users", json=user_payload)
    assert r.status_code == status.HTTP_201_CREATED
    user = r.json()
    user_id = user["id"]

    # ------------------------------------------------------------------ #
    # 2. Log workout                                                     #
    # ------------------------------------------------------------------ #
    workout_payload = {
        "user_id": user_id,
        "activity": "Bench Press",
        "sets": 3,
        "reps": 10,
        "weight": 100.0,
    }
    r = await client.post("/api/v1/workouts", json=workout_payload)
    assert r.status_code == status.HTTP_201_CREATED
    workout = r.json()
    workout_id = workout["id"]

    # ------------------------------------------------------------------ #
    # 3. Log sleep                                                       #
    # ------------------------------------------------------------------ #
    sleep_payload = {
        "user_id": user_id,
        "hours": 7.0,
        "quality": 4,
        "soreness": 2,
        "mood": 7,
    }
    r = await client.post("/api/v1/sleep", json=sleep_payload)
    assert r.status_code == status.HTTP_201_CREATED
    sleep = r.json()
    sleep_id = sleep["id"]

    # ------------------------------------------------------------------ #
    # 4. List workouts & sleep                                           #
    # ------------------------------------------------------------------ #
    r = await client.get(f"/api/v1/users/{user_id}/workouts")
    assert r.status_code == status.HTTP_200_OK
    assert any(w["id"] == workout_id for w in r.json())

    r = await client.get(f"/api/v1/users/{user_id}/sleep")
    assert r.status_code == status.HTTP_200_OK
    assert any(s["id"] == sleep_id for s in r.json())

    # ------------------------------------------------------------------ #
    # 5. Store feedback                                                  #
    # ------------------------------------------------------------------ #
    feedback_payload = {
        "user_id": user_id,
        "source": "rule",
        "payload": {"note": "great job"},
        "latency_ms": 5,
    }
    r = await client.post("/api/v1/feedback", json=feedback_payload)
    assert r.status_code == status.HTTP_201_CREATED
    fb = r.json()
    fb_id = fb["id"]

    # ------------------------------------------------------------------ #
    # 6. List feedback                                                   #
    # ------------------------------------------------------------------ #
    r = await client.get(f"/api/v1/users/{user_id}/feedback")
    assert r.status_code == status.HTTP_200_OK
    assert any(f["id"] == fb_id for f in r.json())
