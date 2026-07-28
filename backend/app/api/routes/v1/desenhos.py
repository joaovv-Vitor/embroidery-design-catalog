import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Annotated

from botocore.exceptions import ClientError
from fastapi import APIRouter, Header, HTTPException, Path, Response, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from starlette.background import BackgroundTask

from app.core.config import get_settings
from app.db.session import DbSession
from app.models import Categoria, Desenho, Matriz
from app.schemas.desenho import (
    AgrupamentoDesenhoResponse,
    AgruparMatrizesRequest,
    AtualizarDesenhoRequest,
    AtualizarFavoritoRequest,
    BaixarMatrizesZipRequest,
    CategoriaDetalheResponse,
    CategorizarDesenhosLoteRequest,
    CategorizarDesenhosLoteResponse,
    DesagruparDesenhoResponse,
    DesenhoDetalheResponse,
    DesenhoResumoResponse,
    FalhaCategorizacaoLoteResponse,
    MatrizVariacaoResponse,
    PrepararAgrupamentoRequest,
)
from app.schemas.lixeira import ConfirmarRemocaoRequest, DesenhoLixeiraResponse
from app.services.agrupamento_desenho import (
    AgrupamentoDesenhoInvalidoError,
    AgrupamentoDesenhoNaoEncontradoError,
    AgrupamentoDesenhoService,
)
from app.services.matrizes_zip import (
    MatrizesZipMuitoGrandeError,
    MatrizesZipService,
    nome_arquivo_zip,
)
from app.services.remocao_desenho import RemocaoDesenhoService
from app.services.storage import ObjectStorage

router = APIRouter(prefix="/desenhos", tags=["desenhos"])

PREVIEW_CACHE_CONTROL = "public, max-age=86400, stale-while-revalidate=604800"


def _recuperavel_ate(excluido_em: datetime) -> datetime:
    return excluido_em + timedelta(days=get_settings().trash_retention_days)


def _resumo_desenho(desenho: Desenho) -> DesenhoResumoResponse:
    return DesenhoResumoResponse(
        id=desenho.id,
        nome=desenho.nome,
        categoria_id=desenho.categoria_id,
        favorito=desenho.favorito,
    )


def _lixeira_desenho(desenho: Desenho) -> DesenhoLixeiraResponse:
    return DesenhoLixeiraResponse(
        id=desenho.id,
        nome=desenho.nome,
        preview_url=f"/api/v1/desenhos/lixeira/{desenho.id}/preview" if desenho.imagem_preview_chave else None,
        excluido_em=desenho.excluido_em,
        recuperavel_ate=_recuperavel_ate(desenho.excluido_em),
        aviso="A remoção não altera cópias físicas em pendrives ou computadores.",
    )


def _categoria_detalhe(desenho: Desenho) -> CategoriaDetalheResponse | None:
    if desenho.categoria is None:
        return None
    return CategoriaDetalheResponse(
        id=desenho.categoria.id,
        nome=desenho.categoria.nome,
        cor=desenho.categoria.cor,
        icone=desenho.categoria.icone,
    )


def _matrizes_do_desenho(desenho: Desenho) -> list[Matriz]:
    return (
        [
            matriz
            for desenho_original in getattr(desenho, "desenhos_agrupados", [])
            for matriz in desenho_original.matrizes
        ]
        if getattr(desenho, "eh_agrupamento", False)
        else desenho.matrizes
    )


def _detalhe_desenho(desenho: Desenho) -> DesenhoDetalheResponse:
    matrizes_desenho = _matrizes_do_desenho(desenho)
    matrizes = [
        MatrizVariacaoResponse(
            id=matriz.id,
            nome_arquivo=matriz.arquivo_backup.nome_original,
            preview_url=f"/api/v1/matrizes/{matriz.id}/preview"
            if getattr(
                getattr(matriz, "desenho", None),
                "imagem_preview_chave",
                desenho.imagem_preview_chave,
            )
            else None,
            formato=matriz.formato,
            rotulo_tamanho=matriz.rotulo_tamanho,
            largura_mm=float(matriz.largura_mm),
            altura_mm=float(matriz.altura_mm),
            quantidade_cores=matriz.quantidade_cores,
            quantidade_pontos=matriz.quantidade_pontos,
            origem_identificacao=matriz.origem_importacao.identificacao if matriz.origem_importacao else None,
            caminho_relativo_origem=matriz.caminho_relativo_origem,
            download_url=f"/api/v1/matrizes/{matriz.id}/download",
        )
        for matriz in sorted(matrizes_desenho, key=lambda matriz: matriz.id)
    ]
    return DesenhoDetalheResponse(
        **_resumo_desenho(desenho).model_dump(),
        descricao=desenho.descricao,
        categoria=_categoria_detalhe(desenho),
        preview_url=f"/api/v1/desenhos/{desenho.id}/preview" if desenho.imagem_preview_chave else None,
        agrupado=getattr(desenho, "eh_agrupamento", False),
        quantidade_variacoes=len(matrizes),
        tamanhos_disponiveis=list(
            dict.fromkeys(
                matriz.rotulo_tamanho
                for matriz in matrizes_desenho
                if matriz.rotulo_tamanho
            )
        ),
        matrizes=matrizes,
    )


def _storage_http_exception(error: ClientError) -> HTTPException:
    error_code = error.response.get("Error", {}).get("Code")
    if error_code in {"404", "NoSuchKey", "NotFound"}:
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado no armazenamento.")
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Não foi possível acessar o armazenamento.")


def _preview_cache_headers(preview_key: str) -> dict[str, str]:
    """Return cache headers tied to the immutable preview storage key."""
    version = hashlib.sha256(preview_key.encode("utf-8")).hexdigest()
    return {
        "Cache-Control": PREVIEW_CACHE_CONTROL,
        "ETag": f'"{version}"',
    }


def _etag_matches(if_none_match: str | None, etag: str) -> bool:
    if if_none_match is None:
        return False

    return any(
        candidate == "*" or candidate.removeprefix("W/") == etag
        for value in if_none_match.split(",")
        if (candidate := value.strip())
    )


async def _obter_desenho_ativo(
    desenho_id: int,
    session: DbSession,
) -> Desenho:
    query = select(Desenho).where(
        Desenho.id == desenho_id,
        Desenho.excluido_em.is_(None),
        Desenho.agrupamento_pai_id.is_(None),
    )
    desenho = await session.scalar(query)
    if desenho is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desenho não encontrado.")
    return desenho


@router.get("/lixeira")
async def listar_lixeira(session: DbSession) -> list[DesenhoLixeiraResponse]:
    query = (
        select(Desenho)
        .where(
            Desenho.excluido_em.is_not(None),
            Desenho.agrupamento_pai_id.is_(None),
        )
        .order_by(Desenho.excluido_em.desc())
    )
    desenhos = (await session.execute(query)).scalars().all()
    return [_lixeira_desenho(desenho) for desenho in desenhos]


@router.get("/lixeira/{desenho_id}/preview")
async def visualizar_preview_lixeira(
    desenho_id: Annotated[int, Path(ge=1)],
    session: DbSession,
) -> StreamingResponse:
    desenho = await session.scalar(
        select(Desenho).where(Desenho.id == desenho_id, Desenho.excluido_em.is_not(None))
    )
    if desenho is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desenho na lixeira não encontrado.")
    if desenho.imagem_preview_chave is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preview não disponível para este desenho.")

    try:
        content_type, content = await ObjectStorage().open_object_stream(desenho.imagem_preview_chave)
    except ClientError as error:
        raise _storage_http_exception(error) from error

    return StreamingResponse(content, media_type=content_type or "image/png")


@router.patch("/categoria-em-lote")
async def categorizar_desenhos_em_lote(
    dados: CategorizarDesenhosLoteRequest,
    session: DbSession,
) -> CategorizarDesenhosLoteResponse:
    categoria = await session.scalar(
        select(Categoria)
        .where(Categoria.id == dados.categoria_id)
        .with_for_update()
    )
    if categoria is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoria não encontrada.")

    desenhos = list(
        (
            await session.scalars(
                select(Desenho)
                .where(
                    Desenho.id.in_(dados.desenho_ids),
                    Desenho.excluido_em.is_(None),
                    Desenho.agrupamento_pai_id.is_(None),
                )
                .order_by(Desenho.id)
                .with_for_update()
            )
        ).all()
    )
    desenhos_por_id = {desenho.id: desenho for desenho in desenhos}
    ids_atualizados: list[int] = []
    falhas: list[FalhaCategorizacaoLoteResponse] = []

    for desenho_id in dados.desenho_ids:
        desenho = desenhos_por_id.get(desenho_id)
        if desenho is None:
            falhas.append(
                FalhaCategorizacaoLoteResponse(
                    desenho_id=desenho_id,
                    motivo="Desenho não encontrado ou está na lixeira.",
                )
            )
            continue
        desenho.categoria_id = dados.categoria_id
        ids_atualizados.append(desenho_id)

    if ids_atualizados:
        await session.commit()

    return CategorizarDesenhosLoteResponse(
        categoria_id=dados.categoria_id,
        solicitados=len(dados.desenho_ids),
        atualizados=len(ids_atualizados),
        desenho_ids_atualizados=ids_atualizados,
        falhas=falhas,
    )


def _agrupamento_response(desenho: Desenho) -> AgrupamentoDesenhoResponse:
    matrizes = [
        matriz
        for desenho_original in desenho.desenhos_agrupados
        for matriz in desenho_original.matrizes
    ]
    return AgrupamentoDesenhoResponse(
        desenho_id=desenho.id,
        nome=desenho.nome,
        quantidade_variacoes=len(matrizes),
        matriz_ids=sorted(matriz.id for matriz in matrizes),
        desenho_ids_originais=sorted(
            desenho_original.id for desenho_original in desenho.desenhos_agrupados
        ),
    )


@router.post("/agrupar/preparar")
async def preparar_agrupamento(
    dados: PrepararAgrupamentoRequest,
    session: DbSession,
) -> list[DesenhoDetalheResponse]:
    desenhos = list(
        (
            await session.scalars(
                select(Desenho)
                .options(
                    selectinload(Desenho.categoria),
                    selectinload(Desenho.matrizes).selectinload(Matriz.origem_importacao),
                    selectinload(Desenho.matrizes).selectinload(Matriz.arquivo_backup),
                )
                .where(
                    Desenho.id.in_(dados.desenho_ids),
                    Desenho.excluido_em.is_(None),
                    Desenho.agrupamento_pai_id.is_(None),
                    Desenho.eh_agrupamento.is_(False),
                )
            )
        ).all()
    )
    desenhos_por_id = {desenho.id: desenho for desenho in desenhos}
    if set(desenhos_por_id) != set(dados.desenho_ids):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Um ou mais desenhos não podem participar deste agrupamento.",
        )
    return [_detalhe_desenho(desenhos_por_id[desenho_id]) for desenho_id in dados.desenho_ids]


@router.post("/agrupar", status_code=status.HTTP_201_CREATED)
async def agrupar_matrizes(
    dados: AgruparMatrizesRequest,
    session: DbSession,
) -> AgrupamentoDesenhoResponse:
    try:
        desenho = await AgrupamentoDesenhoService().agrupar(
            session,
            dados.matriz_ids,
            dados.nome,
        )
    except AgrupamentoDesenhoNaoEncontradoError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except AgrupamentoDesenhoInvalidoError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    return _agrupamento_response(desenho)


@router.post("/{desenho_id}/desagrupar")
async def desagrupar_matrizes(
    desenho_id: Annotated[int, Path(ge=1)],
    session: DbSession,
) -> DesagruparDesenhoResponse:
    try:
        desenho_ids = await AgrupamentoDesenhoService().desagrupar(
            session,
            desenho_id,
        )
    except AgrupamentoDesenhoNaoEncontradoError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except AgrupamentoDesenhoInvalidoError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    return DesagruparDesenhoResponse(
        desenho_id_removido=desenho_id,
        desenho_ids_restaurados=desenho_ids,
    )


@router.post("/{desenho_id}/download-zip")
async def baixar_matrizes_zip(
    desenho_id: Annotated[int, Path(ge=1)],
    dados: BaixarMatrizesZipRequest,
    session: DbSession,
) -> FileResponse:
    desenho = await session.scalar(
        select(Desenho)
        .options(
            selectinload(Desenho.matrizes).selectinload(Matriz.arquivo_backup),
            selectinload(Desenho.desenhos_agrupados)
            .selectinload(Desenho.matrizes)
            .selectinload(Matriz.arquivo_backup),
        )
        .where(
            Desenho.id == desenho_id,
            Desenho.excluido_em.is_(None),
            Desenho.agrupamento_pai_id.is_(None),
        )
    )
    if desenho is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desenho não encontrado.")

    matrizes_por_id = {matriz.id: matriz for matriz in _matrizes_do_desenho(desenho)}
    if not set(dados.matriz_ids).issubset(matrizes_por_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uma ou mais matrizes não pertencem a este desenho.",
        )
    matrizes = [matrizes_por_id[matriz_id] for matriz_id in dados.matriz_ids]

    try:
        zip_path = await asyncio.to_thread(MatrizesZipService().criar, matrizes)
    except MatrizesZipMuitoGrandeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(error),
        ) from error
    except ClientError as error:
        raise _storage_http_exception(error) from error

    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=nome_arquivo_zip(desenho.nome),
        background=BackgroundTask(zip_path.unlink, missing_ok=True),
    )


@router.get("/{desenho_id}/preview")
async def visualizar_preview(
    desenho_id: Annotated[int, Path(ge=1)],
    session: DbSession,
    if_none_match: Annotated[str | None, Header()] = None,
) -> Response:
    desenho = await _obter_desenho_ativo(desenho_id, session)
    if desenho.imagem_preview_chave is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preview não disponível para este desenho.")

    cache_headers = _preview_cache_headers(desenho.imagem_preview_chave)
    if _etag_matches(if_none_match, cache_headers["ETag"]):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=cache_headers)

    try:
        content_type, content = await ObjectStorage().open_object_stream(desenho.imagem_preview_chave)
    except ClientError as error:
        raise _storage_http_exception(error) from error

    return StreamingResponse(
        content,
        media_type=content_type or "image/png",
        headers=cache_headers,
    )


@router.get("/{desenho_id}")
async def obter_desenho(
    desenho_id: Annotated[int, Path(ge=1)],
    session: DbSession,
) -> DesenhoDetalheResponse:
    query = (
        select(Desenho)
        .options(
            selectinload(Desenho.categoria),
            selectinload(Desenho.matrizes).selectinload(Matriz.origem_importacao),
            selectinload(Desenho.matrizes).selectinload(Matriz.arquivo_backup),
            selectinload(Desenho.desenhos_agrupados)
            .selectinload(Desenho.matrizes)
            .selectinload(Matriz.origem_importacao),
            selectinload(Desenho.desenhos_agrupados)
            .selectinload(Desenho.matrizes)
            .selectinload(Matriz.arquivo_backup),
        )
        .where(
            Desenho.id == desenho_id,
            Desenho.excluido_em.is_(None),
            Desenho.agrupamento_pai_id.is_(None),
        )
    )
    desenho = await session.scalar(query)
    if desenho is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desenho não encontrado.")
    return _detalhe_desenho(desenho)


@router.patch("/{desenho_id}")
async def atualizar_desenho(
    desenho_id: Annotated[int, Path(ge=1)],
    dados: AtualizarDesenhoRequest,
    session: DbSession,
) -> DesenhoResumoResponse:
    desenho = await _obter_desenho_ativo(desenho_id, session)

    valores = dados.model_dump(exclude_unset=True)
    if "nome" in valores:
        desenho.nome = valores["nome"]
    if "categoria_id" in valores:
        categoria_id = valores["categoria_id"]
        if categoria_id is not None and await session.get(Categoria, categoria_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoria não encontrada.")
        desenho.categoria_id = valores["categoria_id"]
    await session.commit()
    return _resumo_desenho(desenho)


@router.patch("/{desenho_id}/favorito")
async def atualizar_favorito(
    desenho_id: Annotated[int, Path(ge=1)],
    dados: AtualizarFavoritoRequest,
    session: DbSession,
) -> DesenhoResumoResponse:
    desenho = await _obter_desenho_ativo(desenho_id, session)

    desenho.favorito = dados.favorito
    await session.commit()
    return _resumo_desenho(desenho)


@router.delete("/{desenho_id}")
async def mover_desenho_para_lixeira(
    desenho_id: Annotated[int, Path(ge=1)],
    dados: ConfirmarRemocaoRequest,
    session: DbSession,
) -> DesenhoLixeiraResponse:
    desenho = await _obter_desenho_ativo(desenho_id, session)
    if desenho.eh_agrupamento:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Desfaça o agrupamento antes de mover este desenho para a lixeira.",
        )
    desenho.excluido_em = datetime.now(timezone.utc)
    await session.commit()

    return _lixeira_desenho(desenho)


@router.post("/{desenho_id}/restaurar")
async def restaurar_desenho(
    desenho_id: Annotated[int, Path(ge=1)],
    session: DbSession,
) -> DesenhoResumoResponse:
    desenho = await session.scalar(
        select(Desenho).where(
            Desenho.id == desenho_id,
            Desenho.excluido_em.is_not(None),
        )
    )
    if desenho is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desenho na lixeira não encontrado.")
    if datetime.now(timezone.utc) > _recuperavel_ate(desenho.excluido_em):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="O prazo para recuperar este desenho expirou.")

    desenho.excluido_em = None
    await session.commit()
    return _resumo_desenho(desenho)


@router.delete("/{desenho_id}/permanente", status_code=status.HTTP_204_NO_CONTENT)
async def excluir_desenho_permanentemente(
    desenho_id: Annotated[int, Path(ge=1)],
    dados: ConfirmarRemocaoRequest,
    session: DbSession,
) -> None:
    query = (
        select(Desenho)
        .options(selectinload(Desenho.matrizes).selectinload(Matriz.arquivo_backup))
        .where(Desenho.id == desenho_id, Desenho.excluido_em.is_not(None))
    )
    desenho = await session.scalar(query)
    if desenho is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desenho na lixeira não encontrado.")

    await RemocaoDesenhoService().excluir_permanentemente(session, desenho)
