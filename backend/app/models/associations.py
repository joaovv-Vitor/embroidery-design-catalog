from sqlalchemy import Column, ForeignKey, Index, Integer, Table

from app.db.base import Base

desenhos_tags = Table(
    "desenhos_tags",
    Base.metadata,
    Column(
        "desenho_id",
        Integer,
        ForeignKey("desenhos.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        Integer,
        ForeignKey("tags.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
    Index("ix_desenhos_tags_tag_id_desenho_id", "tag_id", "desenho_id"),
)
