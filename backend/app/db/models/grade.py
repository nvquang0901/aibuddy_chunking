"""Grade model."""

from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import BaseModel

if TYPE_CHECKING:
    from app.db.models.book import Book
    from app.db.models.series import Series


class Grade(BaseModel):
    """Grade (Khối lớp) model."""

    __tablename__ = "grades"
    __table_args__ = (
        UniqueConstraint("series_id", "grade_number", name="uq_grades_series_grade"),
        CheckConstraint("grade_number >= 1 AND grade_number <= 12", name="ck_grades_grade_number"),
    )

    series_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("series.id", ondelete="CASCADE"),
        nullable=False,
    )
    grade_number: Mapped[int] = mapped_column(Integer, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    series: Mapped["Series"] = relationship("Series", back_populates="grades")
    books: Mapped[List["Book"]] = relationship(
        "Book",
        back_populates="grade",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Grade(series_id={self.series_id}, grade_number={self.grade_number})>"
