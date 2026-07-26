from __future__ import annotations

from app.api.routes.v1.catalogo import _filtro_tag, pesquisar_desenhos
from app.main import app


class _EmptyResult:
    def scalars(self) -> _EmptyResult:
        return self

    def all(self) -> list[object]:
        return []


class _CatalogSession:
    def __init__(self) -> None:
        self.total_query: object | None = None
        self.items_query: object | None = None

    async def scalar(self, query: object) -> int:
        self.total_query = query
        return 0

    async def execute(self, query: object) -> _EmptyResult:
        self.items_query = query
        return _EmptyResult()


def test_catalog_documents_tag_filter() -> None:
    parameters = app.openapi()["paths"]["/api/v1/catalogo/desenhos"]["get"][
        "parameters"
    ]
    tag_parameter = next(
        parameter for parameter in parameters if parameter["name"] == "tag_id"
    )

    assert tag_parameter["schema"]["anyOf"][0]["minimum"] == 1
    assert "tag" in tag_parameter["description"].lower()


def test_tag_filter_uses_drawing_tag_association() -> None:
    query = str(_filtro_tag(5))

    assert "EXISTS" in query
    assert "desenhos_tags" in query
    assert "tags.id" in query


async def test_tag_filter_combines_with_existing_catalog_filters() -> None:
    session = _CatalogSession()

    response = await pesquisar_desenhos(
        session=session,  # type: ignore[arg-type]
        busca="coelhinha",
        categoria_id=2,
        tag_id=5,
        somente_favoritos=True,
    )

    assert response.itens == []
    assert session.total_query is not None
    assert session.items_query is not None

    total_query = str(session.total_query)
    items_query = str(session.items_query)
    for query in (total_query, items_query):
        assert "desenhos_tags" in query
        assert "desenhos.categoria_id =" in query
        assert "desenhos.favorito IS true" in query
        assert "desenhos.nome" in query
        assert "categorias.nome" in query
