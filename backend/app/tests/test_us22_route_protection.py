from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.session import get_db_session
from app.main import app


class _EmptySession:
    async def scalar(self, _query: object) -> None:
        return None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/catalogo/desenhos"),
        ("GET", "/api/v1/categorias"),
        ("GET", "/api/v1/desenhos/1"),
        ("POST", "/api/v1/importacoes/lotes"),
        ("GET", "/api/v1/matrizes/1/download"),
        ("GET", "/api/v1/vitrines"),
        ("POST", "/api/v1/vitrines"),
    ],
)
async def test_administrative_routes_require_authentication(
    method: str,
    path: str,
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.request(method, path)

    assert response.status_code == 401
    assert response.json() == {"detail": "Sessão inválida ou expirada."}
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.asyncio
async def test_public_showcase_and_health_remain_available_without_session() -> None:
    async def override_session() -> AsyncIterator[_EmptySession]:
        yield _EmptySession()

    app.dependency_overrides[get_db_session] = override_session
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            health = await client.get("/health")
            showcase = await client.get(
                "/api/v1/vitrines/public-showcase-token-with-enough-length"
            )
    finally:
        app.dependency_overrides.clear()

    assert health.status_code == 200
    assert showcase.status_code == 404
    assert showcase.json() == {"detail": "Vitrine não encontrada."}


def test_openapi_marks_only_administrative_operations_as_protected() -> None:
    paths = app.openapi()["paths"]

    assert paths["/api/v1/catalogo/desenhos"]["get"]["security"]
    assert paths["/api/v1/categorias"]["get"]["security"]
    assert paths["/api/v1/desenhos/{desenho_id}"]["get"]["security"]
    assert paths["/api/v1/importacoes/lotes"]["post"]["security"]
    assert paths["/api/v1/matrizes/{matriz_id}/download"]["get"]["security"]
    assert paths["/api/v1/vitrines"]["get"]["security"]
    assert paths["/api/v1/vitrines"]["post"]["security"]

    assert "security" not in paths["/api/v1/vitrines/{token}"]["get"]
    assert (
        "security"
        not in paths[
            "/api/v1/vitrines/{token}/itens/{item_token}/preview"
        ]["get"]
    )
