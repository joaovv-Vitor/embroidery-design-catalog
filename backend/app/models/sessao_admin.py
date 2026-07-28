from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SessaoAdmin(Base):
    __tablename__ = "sessoes_admin"
    __table_args__ = (
        CheckConstraint(
            "char_length(token_hash) = 64",
            name="ck_sessoes_admin_token_hash_sha256",
        ),
        CheckConstraint(
            "expira_em > criado_em",
            name="ck_sessoes_admin_expiracao",
        ),
        Index(
            "ix_sessoes_admin_revogado_em_expira_em",
            "revogado_em",
            "expira_em",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    persistente: Mapped[bool] = mapped_column(Boolean, server_default="false")
    dispositivo: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ultimo_uso_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revogado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
