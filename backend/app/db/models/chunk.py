"""Chunk model."""

from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import BaseModel

if TYPE_CHECKING:
    from app.db.models.entity import Entity
    from app.db.models.section import Section


class Chunk(BaseModel):
    """Chunk (Đoạn text) model with versioning support."""

    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint(
            "section_id", "chunk_index", "version",
            name="uq_chunks_section_index_version"
        ),
    )

    section_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sections.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    semantic_topic: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    strategy_used: Mapped[str] = mapped_column(
        String(50), default="hybrid", server_default="hybrid", nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    position_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    position_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Relationships
    section: Mapped["Section"] = relationship("Section", back_populates="chunks")
    entities: Mapped[List["Entity"]] = relationship(
        "Entity",
        back_populates="chunk",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Chunk(index={self.chunk_index}, version={self.version}, active={self.is_active})>"
