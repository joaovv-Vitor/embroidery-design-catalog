from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.categoria import Categoria
    from app.models.item_vitrine import ItemVitrine
    from app.models.matriz import Matriz


class Desenho(Base):
    __tablename__ = "desenhos"
    __table_args__ = (
        CheckConstraint(
            "NOT eh_agrupamento OR agrupamento_pai_id IS NULL",
            name="ck_desenhos_agrupamento_sem_pai",
        ),
        Index(
            "ix_desenhos_catalogo_criado_em_id",
            "criado_em",
            "id",
            postgresql_where=text("excluido_em IS NULL"),
        ),
        Index(
            "ix_desenhos_catalogo_categoria_criado_em_id",
            "categoria_id",
            "criado_em",
            "id",
            postgresql_where=text("excluido_em IS NULL"),
        ),
        Index(
            "ix_desenhos_catalogo_favoritos_criado_em_id",
            "criado_em",
            "id",
            postgresql_where=text("excluido_em IS NULL AND favorito IS TRUE"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    categoria_id: Mapped[int | None] = mapped_column(ForeignKey("categorias.id", ondelete="SET NULL"), index=True)
    agrupamento_pai_id: Mapped[int | None] = mapped_column(
        ForeignKey("desenhos.id", ondelete="RESTRICT"),
        index=True,
    )
    nome: Mapped[str] = mapped_column(String(255))
    descricao: Mapped[str | None] = mapped_column(Text)
    imagem_preview_chave: Mapped[str | None] = mapped_column(String(512))
    favorito: Mapped[bool] = mapped_column(Boolean, server_default="false")
    eh_agrupamento: Mapped[bool] = mapped_column(Boolean, server_default="false")
    excluido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    categoria: Mapped["Categoria | None"] = relationship(back_populates="desenhos")
    agrupamento_pai: Mapped["Desenho | None"] = relationship(
        back_populates="desenhos_agrupados",
        foreign_keys=[agrupamento_pai_id],
        remote_side=[id],
    )
    desenhos_agrupados: Mapped[list["Desenho"]] = relationship(
        back_populates="agrupamento_pai",
        foreign_keys=[agrupamento_pai_id],
        order_by="Desenho.id",
    )
    matrizes: Mapped[list["Matriz"]] = relationship(back_populates="desenho", cascade="all, delete-orphan")
    itens_vitrine: Mapped[list["ItemVitrine"]] = relationship(back_populates="desenho")
