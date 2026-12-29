from collections.abc import Iterator
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from ventes_de_garage_api.db import get_session
from ventes_de_garage_api.main import app


def test_health_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_base_indisponible(client: TestClient) -> None:
    session_en_panne = MagicMock(spec=Session)
    session_en_panne.execute.side_effect = OperationalError("SELECT 1", {}, Exception())

    def override() -> Iterator[Session]:
        yield session_en_panne

    app.dependency_overrides[get_session] = override

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}


def test_documentation_openapi_exposee(client: TestClient) -> None:
    response = client.get("/api/openapi.json")

    assert response.status_code == 200
    assert "/api/health" in response.json()["paths"]
