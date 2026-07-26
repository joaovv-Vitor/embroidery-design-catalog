from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.routes.v1.desenhos import atualizar_desenho
from app.main import app
from app.models import Desenho, Tag
from app.schemas.desenho import AtualizarDesenhoRequest


def _tag(tag_id: int, nome: str) -> Tag:
    tag = Tag(nome=nome)
    tag.id = tag_id
    tag.criado_em = datetime.now(UTC)
    return tag


def _desenho(tags: list[Tag]) -> Desenho:
    desenho = Desenho(nome="Coelhinha")
    desenho.id = 18
    desenho.categoria_id = None
    desenho.favorito = False
    desenho.tags = tags
    return desenho


def test_drawing_contracts_expose_tags_and_accept_tag_ids() -> None:
    schemas = app.openapi()["components"]["schemas"]

    assert "tag_ids" in schemas["AtualizarDesenhoRequest"]["properties"]
    assert "tags" in schemas["DesenhoResumoResponse"]["properties"]
    assert "tags" in schemas["DesenhoCardResponse"]["properties"]
    assert "tags" in schemas["DesenhoDetalheResponse"]["properties"]


def test_tag_ids_distinguish_omitted_empty_and_invalid_values() -> None:
    omitted = AtualizarDesenhoRequest()
    empty = AtualizarDesenhoRequest(tag_ids=[])

    assert omitted.model_dump(exclude_unset=True) == {}
    assert empty.model_dump(exclude_unset=True) == {"tag_ids": []}

    with pytest.raises(ValidationError):
        AtualizarDesenhoRequest(tag_ids=None)
    with pytest.raises(ValidationError):
        AtualizarDesenhoRequest(tag_ids=[0])
    with pytest.raises(ValidationError):
        AtualizarDesenhoRequest(tag_ids=[2, 2])


class _ScalarTags:
    def __init__(self, tags: list[Tag]) -> None:
        self.tags = tags

    def all(self) -> list[Tag]:
        return self.tags


class _DrawingUpdateSession:
    def __init__(self, desenho: Desenho, tags: list[Tag]) -> None:
        self.desenho = desenho
        self.tags = tags
        self.committed = False
        self.tags_queried = False

    async def scalar(self, _query: object) -> Desenho:
        return self.desenho

    async def scalars(self, _query: object) -> _ScalarTags:
        self.tags_queried = True
        return _ScalarTags(self.tags)

    async def commit(self) -> None:
        self.committed = True


@pytest.mark.asyncio
async def test_drawing_can_receive_multiple_tags() -> None:
    antiga = _tag(1, "Antiga")
    infantil = _tag(2, "Infantil")
    pascoa = _tag(5, "Páscoa")
    desenho = _desenho([antiga])
    session = _DrawingUpdateSession(desenho, [pascoa, infantil])

    response = await atualizar_desenho(
        18,
        AtualizarDesenhoRequest(tag_ids=[2, 5]),
        session=session,  # type: ignore[arg-type]
    )

    assert [tag.id for tag in desenho.tags] == [2, 5]
    assert [tag.nome for tag in response.tags] == ["Infantil", "Páscoa"]
    assert session.committed is True


@pytest.mark.asyncio
async def test_empty_tag_list_removes_links() -> None:
    desenho = _desenho([_tag(2, "Infantil")])
    session = _DrawingUpdateSession(desenho, [])

    response = await atualizar_desenho(
        18,
        AtualizarDesenhoRequest(tag_ids=[]),
        session=session,  # type: ignore[arg-type]
    )

    assert desenho.tags == []
    assert response.tags == []
    assert session.tags_queried is False


@pytest.mark.asyncio
async def test_omitted_tag_ids_preserve_existing_links() -> None:
    infantil = _tag(2, "Infantil")
    desenho = _desenho([infantil])
    session = _DrawingUpdateSession(desenho, [])

    response = await atualizar_desenho(
        18,
        AtualizarDesenhoRequest(nome="Coelhinha no bastidor"),
        session=session,  # type: ignore[arg-type]
    )

    assert desenho.tags == [infantil]
    assert response.tags[0].id == 2
    assert session.tags_queried is False


@pytest.mark.asyncio
async def test_unknown_tag_does_not_change_drawing() -> None:
    antiga = _tag(1, "Antiga")
    infantil = _tag(2, "Infantil")
    desenho = _desenho([antiga])
    session = _DrawingUpdateSession(desenho, [infantil])

    with pytest.raises(HTTPException) as error:
        await atualizar_desenho(
            18,
            AtualizarDesenhoRequest(tag_ids=[2, 99]),
            session=session,  # type: ignore[arg-type]
        )

    assert error.value.status_code == 404
    assert error.value.detail == "Tags não encontradas: 99."
    assert desenho.tags == [antiga]
    assert session.committed is False
