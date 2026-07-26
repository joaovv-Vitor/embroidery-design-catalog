from __future__ import annotations

import unicodedata
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base
from app.models.associations import desenhos_tags

if TYPE_CHECKING:
    from app.models.desenho import Desenho

TAG_NAME_MAX_LENGTH = 120


def limpar_nome_tag(nome: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", nome).split())


def normalizar_nome_tag(nome: str) -> str:
    return limpar_nome_tag(nome).casefold()


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint(
            "nome_normalizado",
            name="uq_tags_nome_normalizado",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(TAG_NAME_MAX_LENGTH))
    nome_normalizado: Mapped[str] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    desenhos: Mapped[list["Desenho"]] = relationship(
        secondary=desenhos_tags,
        back_populates="tags",
    )

    @validates("nome")
    def validar_nome(self, _: str, nome: str) -> str:
        nome_limpo = limpar_nome_tag(nome)
        if not nome_limpo:
            raise ValueError("O nome da tag é obrigatório.")
        if len(nome_limpo) > TAG_NAME_MAX_LENGTH:
            raise ValueError(f"O nome da tag deve ter no máximo {TAG_NAME_MAX_LENGTH} caracteres.")

        self.nome_normalizado = normalizar_nome_tag(nome_limpo)
        return nome_limpo
