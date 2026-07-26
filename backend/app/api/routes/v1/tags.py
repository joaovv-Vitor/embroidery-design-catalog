from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.session import DbSession
from app.models import Tag
from app.models.associations import desenhos_tags
from app.models.tag import normalizar_nome_tag
from app.schemas.tag import AtualizarTagRequest, CriarTagRequest, TagResponse

router = APIRouter(prefix="/tags", tags=["tags"])


def _tag_response(tag: Tag) -> TagResponse:
    return TagResponse(
        id=tag.id,
        nome=tag.nome,
        criado_em=tag.criado_em,
    )


def _tag_duplicada() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Já existe uma tag com este nome.",
    )


def _tag_vinculada() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A tag possui desenhos vinculados. Remova os vínculos antes de excluí-la.",
    )


async def _obter_tag(tag_id: int, session: DbSession) -> Tag:
    tag = await session.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag não encontrada.",
        )
    return tag


async def _validar_nome_disponivel(
    nome: str,
    session: DbSession,
    tag_id: int | None = None,
) -> None:
    query = select(Tag.id).where(
        Tag.nome_normalizado == normalizar_nome_tag(nome)
    )
    if tag_id is not None:
        query = query.where(Tag.id != tag_id)

    if await session.scalar(query) is not None:
        raise _tag_duplicada()


async def _commit_nome(session: DbSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise _tag_duplicada() from error


@router.get("")
async def listar_tags(session: DbSession) -> list[TagResponse]:
    query = select(Tag).order_by(Tag.nome_normalizado, Tag.id)
    tags = (await session.execute(query)).scalars().all()
    return [_tag_response(tag) for tag in tags]


@router.post("", status_code=status.HTTP_201_CREATED)
async def criar_tag(
    dados: CriarTagRequest,
    session: DbSession,
) -> TagResponse:
    await _validar_nome_disponivel(dados.nome, session)

    tag = Tag(nome=dados.nome)
    session.add(tag)
    await _commit_nome(session)
    await session.refresh(tag)
    return _tag_response(tag)


@router.get("/{tag_id}")
async def obter_tag(
    tag_id: Annotated[int, Path(ge=1)],
    session: DbSession,
) -> TagResponse:
    return _tag_response(await _obter_tag(tag_id, session))


@router.patch("/{tag_id}")
async def atualizar_tag(
    tag_id: Annotated[int, Path(ge=1)],
    dados: AtualizarTagRequest,
    session: DbSession,
) -> TagResponse:
    tag = await _obter_tag(tag_id, session)
    await _validar_nome_disponivel(dados.nome, session, tag_id)

    tag.nome = dados.nome
    await _commit_nome(session)
    await session.refresh(tag)
    return _tag_response(tag)


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def excluir_tag(
    tag_id: Annotated[int, Path(ge=1)],
    session: DbSession,
) -> None:
    tag = await _obter_tag(tag_id, session)
    desenho_vinculado = await session.scalar(
        select(desenhos_tags.c.desenho_id)
        .where(desenhos_tags.c.tag_id == tag_id)
        .limit(1)
    )
    if desenho_vinculado is not None:
        raise _tag_vinculada()

    await session.delete(tag)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise _tag_vinculada() from error
