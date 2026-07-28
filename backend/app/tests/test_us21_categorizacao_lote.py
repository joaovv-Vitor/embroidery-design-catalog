from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.routes.v1.desenhos import categorizar_desenhos_em_lote
from app.main import app
from app.schemas.desenho import CategorizarDesenhosLoteRequest


class _ScalarResult:
    def __init__(self, desenhos: list[SimpleNamespace]) -> None:
        self._desenhos = desenhos

    def all(self) -> list[SimpleNamespace]:
        return self._desenhos


class _Session:
    def __init__(self, desenhos: list[SimpleNamespace], *, categoria_existe: bool = True) -> None:
        self._desenhos = desenhos
        self._categoria_existe = categoria_existe
        self.committed = False

    async def scalar(self, _query: object) -> SimpleNamespace | None:
        if not self._categoria_existe:
            return None
        return SimpleNamespace(id=4)

    async def scalars(self, _query: object) -> _ScalarResult:
        return _ScalarResult(self._desenhos)

    async def commit(self) -> None:
        self.committed = True


def test_bulk_category_route_is_documented() -> None:
    schema = app.openapi()

    assert "patch" in schema["paths"]["/api/v1/desenhos/categoria-em-lote"]


def test_bulk_category_request_rejects_duplicate_ids() -> None:
    with pytest.raises(ValidationError):
        CategorizarDesenhosLoteRequest(
            desenho_ids=[1, 1],
            categoria_id=2,
        )


@pytest.mark.asyncio
async def test_bulk_category_rejects_unknown_category_without_changes() -> None:
    desenho = SimpleNamespace(id=1, categoria_id=None)
    session = _Session([desenho], categoria_existe=False)

    with pytest.raises(HTTPException) as error:
        await categorizar_desenhos_em_lote(
            dados=CategorizarDesenhosLoteRequest(
                desenho_ids=[1],
                categoria_id=99,
            ),
            session=session,
        )

    assert error.value.status_code == 404
    assert desenho.categoria_id is None
    assert session.committed is False


@pytest.mark.asyncio
async def test_bulk_category_updates_valid_drawings_and_reports_missing_ones() -> None:
    desenho = SimpleNamespace(id=1, categoria_id=None)
    session = _Session([desenho])

    response = await categorizar_desenhos_em_lote(
        dados=CategorizarDesenhosLoteRequest(
            desenho_ids=[1, 99],
            categoria_id=4,
        ),
        session=session,
    )

    assert desenho.categoria_id == 4
    assert response.solicitados == 2
    assert response.atualizados == 1
    assert response.desenho_ids_atualizados == [1]
    assert response.falhas[0].desenho_id == 99
    assert "lixeira" in response.falhas[0].motivo
    assert session.committed is True
