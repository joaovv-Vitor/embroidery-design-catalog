from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

CATALOG_DEFAULT_PAGE_SIZE = 12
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
    preview_url: str | None
    agrupado: bool = False
    quantidade_variacoes: int = 1
    tamanhos_disponiveis: list[str] = Field(default_factory=list)


class CatalogoDesenhosResponse(BaseModel):
    itens: list[DesenhoCardResponse]
    total: int
    pagina: int
    por_pagina: int
    total_paginas: int
    tem_mais: bool


class MatrizVariacaoResponse(BaseModel):
    id: int
    nome_arquivo: str
    preview_url: str | None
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


class AtualizarFavoritoRequest(BaseModel):
    favorito: bool


class CategorizarDesenhosLoteRequest(BaseModel):
    desenho_ids: list[int] = Field(min_length=1, max_length=500)
    categoria_id: int = Field(ge=1)

    @field_validator("desenho_ids")
    @classmethod
    def validar_desenho_ids(cls, desenho_ids: list[int]) -> list[int]:
        if any(desenho_id < 1 for desenho_id in desenho_ids):
            raise ValueError("Os IDs dos desenhos devem ser maiores que zero.")
        if len(desenho_ids) != len(set(desenho_ids)):
            raise ValueError("Cada desenho deve aparecer somente uma vez.")
        return desenho_ids


class FalhaCategorizacaoLoteResponse(BaseModel):
    desenho_id: int
    motivo: str


class CategorizarDesenhosLoteResponse(BaseModel):
    categoria_id: int
    solicitados: int
    atualizados: int
    desenho_ids_atualizados: list[int]
    falhas: list[FalhaCategorizacaoLoteResponse]


class AgruparMatrizesRequest(BaseModel):
    matriz_ids: list[int] = Field(min_length=2, max_length=100)
    nome: str = Field(min_length=1, max_length=255)

    @field_validator("matriz_ids")
    @classmethod
    def validar_matriz_ids(cls, matriz_ids: list[int]) -> list[int]:
        if any(matriz_id < 1 for matriz_id in matriz_ids):
            raise ValueError("Os IDs das matrizes devem ser maiores que zero.")
        if len(matriz_ids) != len(set(matriz_ids)):
            raise ValueError("Cada matriz deve aparecer somente uma vez.")
        return matriz_ids

    @field_validator("nome")
    @classmethod
    def normalizar_nome(cls, nome: str) -> str:
        nome = nome.strip()
        if not nome:
            raise ValueError("Informe o nome do desenho agrupado.")
        return nome


class PrepararAgrupamentoRequest(BaseModel):
    desenho_ids: list[int] = Field(min_length=2, max_length=100)

    @field_validator("desenho_ids")
    @classmethod
    def validar_desenho_ids(cls, desenho_ids: list[int]) -> list[int]:
        if any(desenho_id < 1 for desenho_id in desenho_ids):
            raise ValueError("Os IDs dos desenhos devem ser maiores que zero.")
        if len(desenho_ids) != len(set(desenho_ids)):
            raise ValueError("Cada desenho deve aparecer somente uma vez.")
        return desenho_ids


class AgrupamentoDesenhoResponse(BaseModel):
    desenho_id: int
    nome: str
    quantidade_variacoes: int
    matriz_ids: list[int]
    desenho_ids_originais: list[int]


class DesagruparDesenhoResponse(BaseModel):
    desenho_id_removido: int
    desenho_ids_restaurados: list[int]


class BaixarMatrizesZipRequest(BaseModel):
    matriz_ids: list[int] = Field(min_length=1, max_length=100)

    @field_validator("matriz_ids")
    @classmethod
    def validar_matriz_ids(cls, matriz_ids: list[int]) -> list[int]:
        if any(matriz_id < 1 for matriz_id in matriz_ids):
            raise ValueError("Os IDs das matrizes devem ser maiores que zero.")
        if len(matriz_ids) != len(set(matriz_ids)):
            raise ValueError("Cada matriz deve aparecer somente uma vez.")
        return matriz_ids
