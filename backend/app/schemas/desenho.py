from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from app.schemas.tag import TagResumoResponse

CATALOG_DEFAULT_PAGE_SIZE = 24
CATALOG_MAX_PAGE_SIZE = 50


class CatalogOrderBy(StrEnum):
    NOME = "nome"
    CRIADO_EM = "criado_em"
    ATUALIZADO_EM = "atualizado_em"


class CatalogOrderDirection(StrEnum):
    ASC = "asc"
    DESC = "desc"


class DesenhoResumoResponse(BaseModel):
    id: int
    nome: str
    categoria_id: int | None
    favorito: bool
    tags: list[TagResumoResponse]


class CategoriaDetalheResponse(BaseModel):
    id: int
    nome: str
    cor: str | None
    icone: str | None


class DesenhoCardResponse(BaseModel):
    id: int
    nome: str
    favorito: bool
    categoria: CategoriaDetalheResponse | None
    tags: list[TagResumoResponse]
    preview_url: str | None


class CatalogoDesenhosResponse(BaseModel):
    itens: list[DesenhoCardResponse]
    total: int
    pagina: int
    por_pagina: int
    total_paginas: int
    tem_mais: bool


class MatrizVariacaoResponse(BaseModel):
    id: int
    formato: str
    rotulo_tamanho: str | None
    largura_mm: float
    altura_mm: float
    quantidade_cores: int
    quantidade_pontos: int
    origem_identificacao: str | None
    caminho_relativo_origem: str | None
    download_url: str


class DesenhoDetalheResponse(DesenhoResumoResponse):
    descricao: str | None
    categoria: CategoriaDetalheResponse | None
    preview_url: str | None
    matrizes: list[MatrizVariacaoResponse]


class AtualizarDesenhoRequest(BaseModel):
    nome: str | None = Field(default=None, max_length=255)
    categoria_id: int | None = Field(default=None, ge=1)
    tag_ids: list[int] | None = None

    @field_validator("tag_ids")
    @classmethod
    def validar_tag_ids(cls, tag_ids: list[int] | None) -> list[int]:
        if tag_ids is None:
            raise ValueError("Informe uma lista de IDs de tags.")
        if any(tag_id < 1 for tag_id in tag_ids):
            raise ValueError("Os IDs das tags devem ser maiores que zero.")
        if len(tag_ids) != len(set(tag_ids)):
            raise ValueError("Uma tag não pode ser vinculada mais de uma vez.")
        return tag_ids


class AtualizarFavoritoRequest(BaseModel):
    favorito: bool
