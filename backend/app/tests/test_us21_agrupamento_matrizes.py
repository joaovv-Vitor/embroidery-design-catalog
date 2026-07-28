from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.routes.v1.catalogo import _card_desenho
from app.main import app
from app.models import Desenho, Matriz
from app.schemas.desenho import AgruparMatrizesRequest
from app.services.agrupamento_desenho import (
    AgrupamentoDesenhoInvalidoError,
    AgrupamentoDesenhoService,
)


class _ScalarResult:
    def __init__(self, values: list[object]) -> None:
        self.values = values

    def all(self) -> list[object]:
        return self.values


class _Session:
    def __init__(
        self,
        scalar_batches: list[list[object]] | None = None,
        scalar_value: object | None = None,
    ) -> None:
        self.scalar_batches = list(scalar_batches or [])
        self.scalar_value = scalar_value
        self.added: list[object] = []
        self.deleted: list[object] = []
        self.group_children_when_added: list[Desenho] | None = None
        self.committed = False
        self.rolled_back = False

    async def scalars(self, _query: object) -> _ScalarResult:
        return _ScalarResult(self.scalar_batches.pop(0))

    async def scalar(self, _query: object) -> object | None:
        return self.scalar_value

    def add(self, value: object) -> None:
        if isinstance(value, Desenho) and value.id is None:
            self.group_children_when_added = list(value.desenhos_agrupados)
            value.id = 99
        self.added.append(value)

    async def flush(self) -> None:
        return None

    async def delete(self, value: object) -> None:
        self.deleted.append(value)

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


def _matriz(
    matriz_id: int,
    desenho: Desenho,
    largura: str,
    altura: str,
) -> Matriz:
    return Matriz(
        id=matriz_id,
        desenho=desenho,
        arquivo_backup_id=matriz_id,
        formato="PES",
        rotulo_tamanho=f"{largura} x {altura} mm",
        largura_mm=Decimal(largura),
        altura_mm=Decimal(altura),
        quantidade_cores=4,
        quantidade_pontos=12000,
    )


def test_group_routes_are_documented() -> None:
    paths = app.openapi()["paths"]

    assert "post" in paths["/api/v1/desenhos/agrupar/preparar"]
    assert "post" in paths["/api/v1/desenhos/agrupar"]
    assert "post" in paths["/api/v1/desenhos/{desenho_id}/desagrupar"]


def test_group_request_normalizes_name_and_rejects_duplicate_matrices() -> None:
    request = AgruparMatrizesRequest(matriz_ids=[10, 20], nome="  Ursinha floral  ")

    assert request.nome == "Ursinha floral"

    with pytest.raises(ValidationError):
        AgruparMatrizesRequest(matriz_ids=[10, 10], nome="Ursinha floral")


@pytest.mark.asyncio
async def test_group_preserves_original_designs_and_their_categories() -> None:
    primeiro = Desenho(id=1, nome="Ursinha 10", categoria_id=7, favorito=False)
    segundo = Desenho(id=2, nome="Ursinha 15", categoria_id=7, favorito=True)
    matriz_10 = _matriz(10, primeiro, "100", "100")
    matriz_15 = _matriz(20, segundo, "150", "150")
    session = _Session(
        scalar_batches=[
            [matriz_10, matriz_15],
            [10, 20],
        ]
    )

    resultado = await AgrupamentoDesenhoService().agrupar(
        session,
        [10, 20],
        "Ursinha floral",
    )

    agrupamento = session.added[0]
    assert isinstance(agrupamento, Desenho)
    assert agrupamento.id == 99
    assert agrupamento.nome == "Ursinha floral"
    assert agrupamento.eh_agrupamento is True
    assert agrupamento.categoria_id == 7
    assert agrupamento.favorito is True
    assert primeiro.nome == "Ursinha 10"
    assert segundo.nome == "Ursinha 15"
    assert primeiro.categoria_id == 7
    assert segundo.categoria_id == 7
    assert primeiro.agrupamento_pai is agrupamento
    assert segundo.agrupamento_pai is agrupamento
    assert matriz_10.desenho is primeiro
    assert matriz_15.desenho is segundo
    assert session.group_children_when_added == [primeiro, segundo]
    assert session.committed is True
    assert resultado.desenho_id == 99
    assert resultado.nome == "Ursinha floral"
    assert resultado.matriz_ids == (10, 20)
    assert resultado.desenho_ids_originais == (1, 2)


@pytest.mark.asyncio
async def test_group_rejects_partial_selection_from_a_design() -> None:
    primeiro = Desenho(id=1, nome="Ursinha", categoria_id=7)
    segundo = Desenho(id=2, nome="Ursinha 15", categoria_id=7)
    matriz_10 = _matriz(10, primeiro, "100", "100")
    _matriz(11, primeiro, "120", "120")
    matriz_15 = _matriz(20, segundo, "150", "150")
    session = _Session(
        scalar_batches=[
            [matriz_10, matriz_15],
            [10, 11, 20],
        ]
    )

    with pytest.raises(AgrupamentoDesenhoInvalidoError, match="todas as variações"):
        await AgrupamentoDesenhoService().agrupar(
            session,
            [10, 20],
            "Ursinha floral",
        )

    assert session.added == []
    assert session.committed is False


@pytest.mark.asyncio
async def test_ungroup_restores_original_cards_without_changing_them() -> None:
    agrupamento = Desenho(id=99, nome="Ursinha floral", eh_agrupamento=True)
    primeiro = Desenho(id=1, nome="Ursinha 10", categoria_id=7)
    segundo = Desenho(id=2, nome="Ursinha 15", categoria_id=8)
    agrupamento.desenhos_agrupados = [primeiro, segundo]
    session = _Session(scalar_value=agrupamento)

    restaurados = await AgrupamentoDesenhoService().desagrupar(session, 99)

    assert restaurados == [1, 2]
    assert primeiro.agrupamento_pai is None
    assert segundo.agrupamento_pai is None
    assert primeiro.categoria_id == 7
    assert segundo.categoria_id == 8
    assert session.deleted == [agrupamento]
    assert session.committed is True


def test_group_card_exposes_variation_count_and_sizes() -> None:
    agrupamento = Desenho(
        id=99,
        nome="Ursinha floral",
        eh_agrupamento=True,
        favorito=False,
    )
    primeiro = Desenho(id=1, nome="Ursinha 10")
    segundo = Desenho(id=2, nome="Ursinha 15")
    _matriz(10, primeiro, "100", "100")
    _matriz(20, segundo, "150", "150")
    agrupamento.desenhos_agrupados = [primeiro, segundo]

    card = _card_desenho(agrupamento)

    assert card.agrupado is True
    assert card.quantidade_variacoes == 2
    assert card.tamanhos_disponiveis == [
        "10 cm",
        "15 cm",
    ]
