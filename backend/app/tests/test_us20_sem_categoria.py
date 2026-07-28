from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.api.routes.v1.catalogo import pesquisar_desenhos


class _Result:
    def __init__(self, desenhos: list[SimpleNamespace]) -> None:
        self._desenhos = desenhos

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[SimpleNamespace]:
        return self._desenhos


class _Session:
    def __init__(self, desenhos: list[SimpleNamespace]) -> None:
        self._desenhos = desenhos
        self.query = None

    async def execute(self, query: object) -> _Result:
        self.query = query
        return _Result(self._desenhos)

    async def scalar(self, _query: object) -> int:
        return len(self._desenhos)


@pytest.mark.asyncio
async def test_uncategorized_filter_combines_with_text_search() -> None:
    session = _Session(
        [
            SimpleNamespace(
                id=1,
                nome="Flor sem categoria",
                favorito=False,
                categoria=None,
                imagem_preview_chave=None,
            ),
        ]
    )

    response = await pesquisar_desenhos(
        session=session,
        busca="flor",
        sem_categoria=True,
    )

    assert response.total == 1
    assert response.itens[0].categoria is None
    assert session.query is not None
    query = str(session.query)
    assert "desenhos.categoria_id IS NULL" in query
    assert "LIKE" in query


@pytest.mark.asyncio
async def test_uncategorized_filter_takes_precedence_over_category_id() -> None:
    session = _Session([])

    await pesquisar_desenhos(
        session=session,
        categoria_id=10,
        sem_categoria=True,
    )

    assert session.query is not None
    assert "desenhos.categoria_id IS NULL" in str(session.query)
