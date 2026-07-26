from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.api.routes.v1.tags import atualizar_tag, criar_tag, excluir_tag
from app.main import app
from app.models import Desenho, Tag
from app.schemas.tag import AtualizarTagRequest, CriarTagRequest


def test_tag_routes_are_documented() -> None:
    paths = app.openapi()["paths"]

    assert {"get", "post"}.issubset(paths["/api/v1/tags"])
    assert {"get", "patch", "delete"}.issubset(
        paths["/api/v1/tags/{tag_id}"]
    )


def test_tag_name_is_required_cleaned_and_limited() -> None:
    tag = CriarTagRequest(nome="  Páscoa \t Infantil  ")

    assert tag.nome == "Páscoa Infantil"

    with pytest.raises(ValidationError):
        CriarTagRequest(nome="   ")
    with pytest.raises(ValidationError):
        CriarTagRequest(nome="a" * 121)


class _DuplicateSession:
    added = False

    async def scalar(self, _query: object) -> int:
        return 1

    def add(self, _tag: Tag) -> None:
        self.added = True


@pytest.mark.asyncio
async def test_duplicate_tag_is_rejected_before_insert() -> None:
    session = _DuplicateSession()

    with pytest.raises(HTTPException) as error:
        await criar_tag(
            CriarTagRequest(nome="  PÁSCOA "),
            session=session,  # type: ignore[arg-type]
        )

    assert error.value.status_code == 409
    assert error.value.detail == "Já existe uma tag com este nome."
    assert session.added is False


class _RenameSession:
    def __init__(self, tag: Tag) -> None:
        self.tag = tag
        self.committed = False

    async def get(self, _model: object, _tag_id: int) -> Tag:
        return self.tag

    async def scalar(self, _query: object) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        raise AssertionError("Rollback não deveria ser necessário.")

    async def refresh(self, _tag: Tag) -> None:
        return None


@pytest.mark.asyncio
async def test_renaming_tag_preserves_drawing_links() -> None:
    tag = Tag(nome="Infantil")
    tag.id = 2
    tag.criado_em = datetime.now(UTC)
    linked_drawing = Desenho(nome="Coelhinha")
    linked_drawing.id = 10
    tag.desenhos.append(linked_drawing)
    session = _RenameSession(tag)

    response = await atualizar_tag(
        2,
        AtualizarTagRequest(nome="  PÁSCOA  "),
        session=session,  # type: ignore[arg-type]
    )

    assert response.nome == "PÁSCOA"
    assert tag.nome_normalizado == "páscoa"
    assert list(tag.desenhos) == [linked_drawing]
    assert session.committed is True


class _LinkedTagSession:
    def __init__(self) -> None:
        self.deleted = False
        self.committed = False

    async def get(self, _model: object, _tag_id: int) -> SimpleNamespace:
        return SimpleNamespace(id=1)

    async def scalar(self, _query: object) -> int:
        return 10

    async def delete(self, _tag: object) -> None:
        self.deleted = True

    async def commit(self) -> None:
        self.committed = True


@pytest.mark.asyncio
async def test_linked_tag_cannot_be_deleted() -> None:
    session = _LinkedTagSession()

    with pytest.raises(HTTPException) as error:
        await excluir_tag(1, session=session)  # type: ignore[arg-type]

    assert error.value.status_code == 409
    assert "Remova os vínculos" in error.value.detail
    assert session.deleted is False
    assert session.committed is False


class _IntegrityErrorSession:
    def __init__(self) -> None:
        self.rolled_back = False

    async def scalar(self, _query: object) -> None:
        return None

    def add(self, _tag: Tag) -> None:
        return None

    async def commit(self) -> None:
        raise IntegrityError("INSERT", {}, Exception("unique violation"))

    async def rollback(self) -> None:
        self.rolled_back = True


@pytest.mark.asyncio
async def test_database_unique_conflict_returns_friendly_error() -> None:
    session = _IntegrityErrorSession()

    with pytest.raises(HTTPException) as error:
        await criar_tag(
            CriarTagRequest(nome="Infantil"),
            session=session,  # type: ignore[arg-type]
        )

    assert error.value.status_code == 409
    assert error.value.detail == "Já existe uma tag com este nome."
    assert session.rolled_back is True
