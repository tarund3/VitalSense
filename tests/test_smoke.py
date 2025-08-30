import httpx
import pytest


@pytest.mark.asyncio
async def test_healthcheck():
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        resp = await client.get("/docs")  # FastAPI auto docs
        assert resp.status_code == 200
