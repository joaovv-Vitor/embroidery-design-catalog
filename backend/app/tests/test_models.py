import app.models  # noqa: F401
from app.db.base import Base


def test_catalog_schema_is_registered() -> None:
    assert set(Base.metadata.tables) == {
        "arquivos_backup",
        "categorias",
        "desenhos",
        "importacoes",
        "itens_importacao",
        "itens_vitrine",
        "matrizes",
        "origens_importacao",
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
