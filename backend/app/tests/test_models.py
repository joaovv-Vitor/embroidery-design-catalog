import app.models  # noqa: F401
from app.db.base import Base
from app.models import Tag
from app.models.tag import normalizar_nome_tag


def test_catalog_schema_is_registered() -> None:
    assert set(Base.metadata.tables) == {
        "arquivos_backup",
        "categorias",
        "desenhos",
        "desenhos_tags",
        "importacoes",
        "itens_importacao",
        "itens_vitrine",
        "matrizes",
        "origens_importacao",
        "tags",
        "vitrines",
    }


def test_matriz_has_required_foreign_keys() -> None:
    matriz = Base.metadata.tables["matrizes"]

    assert {foreign_key.target_fullname for foreign_key in matriz.foreign_keys} == {
        "arquivos_backup.id",
        "desenhos.id",
        "origens_importacao.id",
    }


def test_desenho_has_catalog_pagination_indexes() -> None:
    desenho = Base.metadata.tables["desenhos"]
    index_names = {index.name for index in desenho.indexes}

    assert {
        "ix_desenhos_catalogo_criado_em_id",
        "ix_desenhos_catalogo_categoria_criado_em_id",
        "ix_desenhos_catalogo_favoritos_criado_em_id",
    }.issubset(index_names)


def test_tag_name_is_cleaned_and_normalized() -> None:
    tag = Tag(nome="  PÁSCOA \t Infantil  ")

    assert tag.nome == "PÁSCOA Infantil"
    assert tag.nome_normalizado == "páscoa infantil"
    assert normalizar_nome_tag("  Páscoa   Infantil ") == tag.nome_normalizado


def test_tag_name_must_not_be_empty() -> None:
    try:
        Tag(nome=" \t ")
    except ValueError as error:
        assert str(error) == "O nome da tag é obrigatório."
    else:
        raise AssertionError("Uma tag vazia deveria ser rejeitada.")


def test_drawing_tag_association_has_constraints_and_filter_index() -> None:
    association = Base.metadata.tables["desenhos_tags"]

    assert [column.name for column in association.primary_key.columns] == [
        "desenho_id",
        "tag_id",
    ]
    assert {
        (
            foreign_key.parent.name,
            foreign_key.target_fullname,
            foreign_key.ondelete,
        )
        for foreign_key in association.foreign_keys
    } == {
        ("desenho_id", "desenhos.id", "CASCADE"),
        ("tag_id", "tags.id", "RESTRICT"),
    }
    assert {index.name for index in association.indexes} == {
        "ix_desenhos_tags_tag_id_desenho_id"
    }


def test_import_batch_has_origin_and_status_constraints() -> None:
    importacao = Base.metadata.tables["importacoes"]
    item = Base.metadata.tables["itens_importacao"]

    assert {
        foreign_key.target_fullname
        for foreign_key in importacao.foreign_keys
    } == {"origens_importacao.id"}
    assert "ck_importacoes_status" in {
        constraint.name for constraint in importacao.constraints
    }
    assert "ck_itens_importacao_status" in {
        constraint.name for constraint in item.constraints
    }
