"""Book repository."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.book import Book
from app.repositories.base import BaseRepository


class BookRepository(BaseRepository[Book]):
    """Repository for Book model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Book, session)

    async def get_by_grade(self, grade_id: UUID) -> List[Book]:
        """Get all books in a grade."""
        result = await self.session.execute(
            select(Book)
            .where(Book.grade_id == grade_id)
            .order_by(Book.book_type)
        )
        return list(result.scalars().all())

    async def get_by_grade_and_type(
        self,
        grade_id: UUID,
        book_type: str,
    ) -> Optional[Book]:
        """Get book by grade and type."""
        result = await self.session.execute(
            select(Book)
            .where(Book.grade_id == grade_id)
            .where(Book.book_type == book_type)
        )
        return result.scalar_one_or_none()

    async def get_with_chapters(self, id: UUID) -> Optional[Book]:
        """Get book with chapters loaded."""
        result = await self.session.execute(
            select(Book)
            .options(selectinload(Book.chapters))
            .where(Book.id == id)
        )
        return result.scalar_one_or_none()

    async def get_by_status(self, status: str) -> List[Book]:
        """Get books by processing status."""
        result = await self.session.execute(
            select(Book)
            .where(Book.processing_status == status)
            .order_by(Book.created_at.desc())
        )
        return list(result.scalars().all())

    async def update_status(
        self,
        id: UUID,
        status: str,
        processed_at: Optional[datetime] = None,
    ) -> Optional[Book]:
        """Update book processing status."""
        data = {"processing_status": status}
        if processed_at:
            data["processed_at"] = processed_at
        return await self.update(id, data)

    async def get_pending_books(self, limit: int = 10) -> List[Book]:
        """Get books pending processing."""
        result = await self.session.execute(
            select(Book)
            .where(Book.processing_status == "pending")
            .order_by(Book.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_status(self) -> dict:
        """Get count of books by status."""
        result = await self.session.execute(
            select(Book.processing_status, func.count(Book.id))
            .group_by(Book.processing_status)
        )
        return {row[0]: row[1] for row in result.all()}

    async def search_by_title(self, query: str, limit: int = 20) -> List[Book]:
        """Search books by title."""
        result = await self.session.execute(
            select(Book)
            .where(Book.title.ilike(f"%{query}%"))
            .order_by(Book.title)
            .limit(limit)
        )
        return list(result.scalars().all())
