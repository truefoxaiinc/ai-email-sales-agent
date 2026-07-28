from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.system import SystemStatus


def test_system_status_endpoint() -> None:
    connected = SystemStatus(database="connected", redis="connected")

    with patch(
        "app.api.v1.system.get_system_status",
        new=AsyncMock(return_value=connected),
    ):
        with TestClient(app) as client:
            response = client.get("/api/v1/system/status")

    assert response.status_code == 200
    assert response.json() == {
        "api": "connected",
        "database": "connected",
        "redis": "connected",
    }
