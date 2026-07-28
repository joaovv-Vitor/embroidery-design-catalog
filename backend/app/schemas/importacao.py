from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ImportacaoStatus(StrEnum):
    AGUARDANDO = "aguardando"
    PROCESSANDO = "processando"
    CONCLUIDO = "concluido"
    CONCLUIDO_COM_ERROS = "concluido_com_erros"


class ItemImportacaoStatus(StrEnum):
    AGUARDANDO = "aguardando"
    PROCESSANDO = "processando"
    IMPORTADO = "importado"
    DUPLICADO = "duplicado"
    INVALIDO = "invalido"
    ERRO = "erro"


class CriarLoteArquivoRequest(BaseModel):
    nome_arquivo: str = Field(min_length=1, max_length=255)
    caminho_relativo: str | None = Field(default=None, max_length=1024)


class CriarImportacaoLoteRequest(BaseModel):
    arquivos: list[CriarLoteArquivoRequest] = Field(min_length=1, max_length=2000)
    identificacao_origem: str | None = Field(default=None, max_length=255)
    nome_lote: str | None = Field(default=None, max_length=255)


class RegistrarFalhaItemRequest(BaseModel):
    status: Literal["invalido", "erro"]
    motivo: str = Field(min_length=1, max_length=1000)


class ItemImportacaoLoteResponse(BaseModel):
    id: int
    nome_arquivo: str
    caminho_relativo: str | None
    status: ItemImportacaoStatus
    matriz_id: int | None
    motivo_falha: str | None


class ImportacaoLoteResponse(BaseModel):
    id: int
    nome_lote: str
    status: ImportacaoStatus
    total_arquivos: int
    arquivos_processados: int
    arquivos_importados: int
    arquivos_duplicados: int
    arquivos_invalidos: int
    arquivos_com_erro: int
    arquivos_com_falha: int
    iniciado_em: datetime
    finalizado_em: datetime | None
    itens: list[ItemImportacaoLoteResponse]


class ImportacaoArquivoResponse(BaseModel):
    importacao_id: int
    item_importacao_id: int
    desenho_id: int
    matriz_id: int
    nome: str
    largura_mm: float
    altura_mm: float
    quantidade_pontos: int
    quantidade_cores: int


class AtualizarItemImportacaoRequest(BaseModel):
    nome: str | None = Field(default=None, max_length=255)
    descricao: str | None = None
    rotulo_tamanho: str | None = Field(default=None, max_length=120)
    largura_mm: float | None = Field(default=None, ge=0)
    altura_mm: float | None = Field(default=None, ge=0)
    quantidade_cores: int | None = Field(default=None, ge=0)
    quantidade_pontos: int | None = Field(default=None, ge=0)
    observacao: str | None = None
