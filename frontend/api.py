"""
Typed sync client for the VitalSense FastAPI.

Offline-friendly: defaults to http://127.0.0.1:8000 but can be overridden via
  export VITALSENSE_API_URL="http://localhost:8000"
Only standard lib, `httpx`, and `typing` are used.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def get_base_url() -> str:
    """Return API base URL, defaulting to local FastAPI server."""
    return os.getenv("VITALSENSE_API_URL", "http://127.0.0.1:8000")


class _HTTPMixin:
    """Shared HTTP helpers."""

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        expected_status: int | List[int] = 200,
        timeout: Optional[float] = None,
    ) -> Any:
        if isinstance(expected_status, int):
            expected = {expected_status}
        else:
            expected = set(expected_status)

        url = f"{self._base_url.rstrip('/')}{path}"
        resp = self._client.request(
            method, url, params=params, json=json, timeout=timeout
        )
        if resp.status_code not in expected:
            raise RuntimeError(
                f"HTTP {resp.status_code} error for {url}: {resp.text.strip()}"
            )
        if resp.status_code == 204:
            return {"status": "deleted"}
        return resp.json()


# --------------------------------------------------------------------------- #
# Public Client                                                               #
# --------------------------------------------------------------------------- #
class VSClient(_HTTPMixin):
    """
    VitalSense API client (sync).

    Usage:
        client = VSClient()
        res = client.create_user("Alice", "alice@example.com")
        client.close()
    """

    def __init__(self, base_url: str | None = None, timeout: float = 10.0):
        self._base_url = base_url or get_base_url()
        self._client = httpx.Client(timeout=timeout, follow_redirects=True)

    # ------------------------------ Users ---------------------------------- #
    def create_user(self, name: str, email: str, **profile_fields) -> Dict[str, Any]:
        payload = {"name": name, "email": email, **profile_fields}
        return self._request("POST", "/api/v1/users", json=payload, expected_status=201)

    def get_user(self, user_id: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/users/{user_id}")

    def list_users(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        params = {"limit": limit, "offset": offset}
        return self._request("GET", "/api/v1/users", params=params)

    def patch_user(self, user_id: int, **fields) -> Dict[str, Any]:
        return self._request("PATCH", f"/api/v1/users/{user_id}", json=fields)

    # ----------------------------- Workouts -------------------------------- #
    def log_workout(
        self,
        user_id: int,
        date: str,
        activity: str,
        sets: int,
        reps: int,
        weight: float | None = None,
        rir: float | None = None,
        comment: str = "",
    ) -> Dict[str, Any]:
        payload = {
            "user_id": user_id,
            "date": date,
            "activity": activity,
            "sets": sets,
            "reps": reps,
            "weight": weight,
            "rir": rir,
            "comment": comment,
        }
        return self._request(
            "POST", "/api/v1/workouts", json=payload, expected_status=201
        )

    def list_workouts(
        self,
        user_id: int,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> List[Dict[str, Any]]:
        params = {"date_from": date_from, "date_to": date_to}
        params = {k: v for k, v in params.items() if v is not None}
        return self._request("GET", f"/api/v1/users/{user_id}/workouts", params=params)

    def get_workout(self, workout_id: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/workouts/{workout_id}")

    def delete_workout(self, workout_id: int) -> Dict[str, Any]:
        return self._request(
            "DELETE", f"/api/v1/workouts/{workout_id}", expected_status=204
        )

    # ------------------------------ Sleep ---------------------------------- #
    def log_sleep(
        self,
        user_id: int,
        date: str,
        hours: float,
        quality: int | None = None,
        soreness: int | None = None,
        mood: int | None = None,
        hrv: int | None = None,
    ) -> Dict[str, Any]:
        payload = {
            "user_id": user_id,
            "date": date,
            "hours": hours,
            "quality": quality,
            "soreness": soreness,
            "mood": mood,
            "hrv": hrv,
        }
        return self._request("POST", "/api/v1/sleep", json=payload, expected_status=201)

    def list_sleep(
        self,
        user_id: int,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> List[Dict[str, Any]]:
        params = {"date_from": date_from, "date_to": date_to}
        params = {k: v for k, v in params.items() if v is not None}
        return self._request("GET", f"/api/v1/users/{user_id}/sleep", params=params)

    def patch_sleep(self, sleep_id: int, **fields) -> Dict[str, Any]:
        return self._request("PATCH", f"/api/v1/sleep/{sleep_id}", json=fields)

    def delete_sleep(self, sleep_id: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/sleep/{sleep_id}", expected_status=204)

    # ----------------------------- Feedback -------------------------------- #
    def store_feedback(
        self,
        user_id: int,
        source: str,
        payload: Dict[str, Any],
        latency_ms: int | None = None,
    ) -> Dict[str, Any]:
        body = {
            "user_id": user_id,
            "source": source,
            "payload": payload,
            "latency_ms": latency_ms or 0,
        }
        return self._request("POST", "/api/v1/feedback", json=body, expected_status=201)

    def list_feedback(self, user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
        params = {"limit": limit}
        return self._request(
            "GET", f"/api/v1/feedback/users/{user_id}/feedback", params=params
        )

    def get_feedback(self, feedback_id: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/feedback/{feedback_id}")

    def generate_feedback(
        self, user_id: int, query: str | None = None, timeout: float = 30.0
    ) -> Dict[str, Any]:
        """
        Trigger server-side Coach generation and return the resulting JSON.

        Returns:
            {
                "feedback_id": int,
                "payload": {...},
                "latency_ms": int,
                "source": "llm" | "rule"
            }
        """
        body = {"query": query}
        return self._request(
            "POST",
            f"/api/v1/feedback/users/{user_id}/generate-feedback",
            json=body,
            expected_status=200,
            timeout=timeout,
        )

    # --------------------------- House-keeping ---------------------------- #
    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


# --------------------------------------------------------------------------- #
# Smoke test                                                                  #
# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    print(f"VitalSense API base URL: {get_base_url()}")
