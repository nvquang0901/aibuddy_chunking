"""Processing job model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import BaseModel

if TYPE_CHECKING:
    from app.db.models.book import Book


class ProcessingJob(BaseModel):
    """Processing job model for tracking book processing."""

    __tablename__ = "processing_jobs"

    book_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("books.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # extract, chunk, embed, full
    status: Mapped[str] = mapped_column(
        String(50), default="pending", server_default="pending"
    )  # pending, processing, completed, failed, cancelled
    progress: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    book: Mapped["Book"] = relationship("Book", back_populates="jobs")

    def __repr__(self) -> str:
        return f"<ProcessingJob(type={self.job_type}, status={self.status}, progress={self.progress})>"
