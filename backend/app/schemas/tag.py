from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.tag import TAG_NAME_MAX_LENGTH, limpar_nome_tag


class TagNomeRequest(BaseModel):
    nome: str = Field(min_length=1, max_length=TAG_NAME_MAX_LENGTH)

    @field_validator("nome", mode="before")
    @classmethod
    def limpar_nome(cls, value: object) -> object:
        if not isinstance(value, str):
            return value

        nome = limpar_nome_tag(value)
        if not nome:
            raise ValueError("O nome da tag é obrigatório.")
        return nome


class CriarTagRequest(TagNomeRequest):
    pass


class AtualizarTagRequest(TagNomeRequest):
    pass


class TagResponse(BaseModel):
    id: int
    nome: str
    criado_em: datetime


class TagResumoResponse(BaseModel):
    id: int
    nome: str
