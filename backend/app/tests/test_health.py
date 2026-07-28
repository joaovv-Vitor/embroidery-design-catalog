import json
import logging
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, settings


@pytest.mark.asyncio
async def test_health_check(caplog: pytest.LogCaptureFixture) -> None:
    transport = ASGITransport(app=app)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health", headers={"CF-Ray": "test-ray"})

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "environment": settings.app_env,
        "version": settings.app_version,
    }

    request_id = response.headers["x-request-id"]
    assert UUID(request_id).hex == request_id
    assert float(response.headers["x-process-time"]) >= 0
    assert response.headers["server-timing"].startswith("app;dur=")

    events = [
        json.loads(record.message)
        for record in caplog.records
        if record.name == "uvicorn.error" and record.message.startswith("{")
    ]
    assert [event["event"] for event in events] == [
        "http_request_started",
        "http_request_finished",
    ]
    assert events[0]["request_id"] == request_id
    assert events[1]["request_id"] == request_id
    assert events[1]["status"] == 200
    assert events[1]["cf_ray"] == "test-ray"
