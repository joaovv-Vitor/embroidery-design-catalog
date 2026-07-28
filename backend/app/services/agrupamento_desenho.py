from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Desenho, Matriz


class AgrupamentoDesenhoNaoEncontradoError(Exception):
    """A selected matrix or grouped design does not exist."""


class AgrupamentoDesenhoInvalidoError(Exception):
    """The selected designs cannot be grouped without losing information."""


@dataclass(frozen=True, slots=True)
class AgrupamentoDesenhoResultado:
    desenho_id: int
    nome: str
    matriz_ids: tuple[int, ...]
    desenho_ids_originais: tuple[int, ...]


class AgrupamentoDesenhoService:
    async def agrupar(
        self,
        session: AsyncSession,
        matriz_ids: list[int],
        nome: str,
    ) -> AgrupamentoDesenhoResultado:
        matrizes = list(
            (
                await session.scalars(
                    select(Matriz)
                    .join(Matriz.desenho)
                    .options(
                        selectinload(Matriz.desenho),
                    )
                    .where(
                        Matriz.id.in_(matriz_ids),
                        Desenho.excluido_em.is_(None),
                        Desenho.agrupamento_pai_id.is_(None),
                        Desenho.eh_agrupamento.is_(False),
                    )
                    .order_by(Matriz.id)
                    .with_for_update()
                )
            ).all()
        )
        matrizes_por_id = {matriz.id: matriz for matriz in matrizes}
        if set(matrizes_por_id) != set(matriz_ids):
            raise AgrupamentoDesenhoNaoEncontradoError(
                "Uma ou mais matrizes não foram encontradas ou já pertencem a um agrupamento."
            )

        desenhos = list({matriz.desenho.id: matriz.desenho for matriz in matrizes}.values())
        if len(desenhos) < 2:
            raise AgrupamentoDesenhoInvalidoError(
                "Selecione matrizes de pelo menos dois desenhos diferentes."
            )

        desenho_ids = [desenho.id for desenho in desenhos]
        todas_matrizes_ids = set(
            (
                await session.scalars(
                    select(Matriz.id)
                    .where(Matriz.desenho_id.in_(desenho_ids))
                    .with_for_update()
                )
            ).all()
        )
        if todas_matrizes_ids != set(matriz_ids):
            raise AgrupamentoDesenhoInvalidoError(
                "Selecione todas as variações dos desenhos escolhidos para agrupá-los."
            )

        categorias = {desenho.categoria_id for desenho in desenhos}
        agrupamento = Desenho(
            nome=nome,
            categoria_id=next(iter(categorias)) if len(categorias) == 1 else None,
            imagem_preview_chave=next(
                (
                    desenho.imagem_preview_chave
                    for desenho in desenhos
                    if desenho.imagem_preview_chave
                ),
                None,
            ),
            favorito=any(desenho.favorito for desenho in desenhos),
            eh_agrupamento=True,
            desenhos_agrupados=desenhos,
        )

        try:
            session.add(agrupamento)
            await session.flush()
            resultado = AgrupamentoDesenhoResultado(
                desenho_id=agrupamento.id,
                nome=agrupamento.nome,
                matriz_ids=tuple(sorted(matriz.id for matriz in matrizes)),
                desenho_ids_originais=tuple(sorted(desenho.id for desenho in desenhos)),
            )
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        return resultado

    async def desagrupar(
        self,
        session: AsyncSession,
        desenho_id: int,
    ) -> list[int]:
        agrupamento = await session.scalar(
            select(Desenho)
            .options(selectinload(Desenho.desenhos_agrupados))
            .where(
                Desenho.id == desenho_id,
                Desenho.eh_agrupamento.is_(True),
                Desenho.excluido_em.is_(None),
            )
            .with_for_update()
        )
        if agrupamento is None:
            raise AgrupamentoDesenhoNaoEncontradoError("Desenho agrupado não encontrado.")

        desenhos = list(agrupamento.desenhos_agrupados)
        desenho_ids = [desenho.id for desenho in desenhos]
        if len(desenhos) < 2:
            raise AgrupamentoDesenhoInvalidoError(
                "O agrupamento não possui desenhos suficientes para ser desfeito."
            )

        for desenho in desenhos:
            desenho.agrupamento_pai = None
        await session.flush()
        await session.delete(agrupamento)

        try:
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        return desenho_ids
