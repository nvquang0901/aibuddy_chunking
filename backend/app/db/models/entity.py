"""Entity model for extracted concepts/terms."""

from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import BaseModel

if TYPE_CHECKING:
    from app.db.models.chunk import Chunk


class Entity(BaseModel):
    """Entity (Key concept/term) model."""

    __tablename__ = "entities"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    entity_type: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # concept, term, person, formula
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    chunk_id: Mapped[Optional[UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("chunks.id", ondelete="CASCADE"),
        nullable=True,
    )

    # Relationships
    chunk: Mapped[Optional["Chunk"]] = relationship("Chunk", back_populates="entities")

    def __repr__(self) -> str:
        return f"<Entity(name={self.name}, type={self.entity_type})>"
