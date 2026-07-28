from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.item_importacao import ItemImportacao
    from app.models.origem_importacao import OrigemImportacao


class Importacao(Base):
    __tablename__ = "importacoes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('aguardando', 'processando', 'concluido', 'concluido_com_erros')",
            name="ck_importacoes_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    origem_importacao_id: Mapped[int | None] = mapped_column(
        ForeignKey("origens_importacao.id", ondelete="SET NULL"),
        index=True,
    )
    nome_lote: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(40), index=True)
    total_arquivos: Mapped[int] = mapped_column(Integer, server_default="0")
    arquivos_importados: Mapped[int] = mapped_column(Integer, server_default="0")
    arquivos_com_falha: Mapped[int] = mapped_column(Integer, server_default="0")
    iniciado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finalizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    origem_importacao: Mapped["OrigemImportacao | None"] = relationship(back_populates="importacoes")
    itens: Mapped[list["ItemImportacao"]] = relationship(
        back_populates="importacao",
        cascade="all, delete-orphan",
        order_by="ItemImportacao.id",
    )
