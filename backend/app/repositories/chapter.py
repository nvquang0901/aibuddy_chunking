"""Chapter repository."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.chapter import Chapter
from app.repositories.base import BaseRepository


class ChapterRepository(BaseRepository[Chapter]):
    """Repository for Chapter model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Chapter, session)

    async def get_by_book(self, book_id: UUID) -> List[Chapter]:
        """Get all chapters in a book."""
        result = await self.session.execute(
            select(Chapter)
            .where(Chapter.book_id == book_id)
            .order_by(Chapter.chapter_number)
        )
        return list(result.scalars().all())

    async def get_by_book_and_number(
        self,
        book_id: UUID,
        chapter_number: int,
    ) -> Optional[Chapter]:
        """Get chapter by book and number."""
        result = await self.session.execute(
            select(Chapter)
            .where(Chapter.book_id == book_id)
            .where(Chapter.chapter_number == chapter_number)
        )
        return result.scalar_one_or_none()

    async def get_with_sections(self, id: UUID) -> Optional[Chapter]:
        """Get chapter with sections loaded."""
        result = await self.session.execute(
            select(Chapter)
            .options(selectinload(Chapter.sections))
            .where(Chapter.id == id)
        )
        return result.scalar_one_or_none()

    async def get_all_with_sections(self, book_id: UUID) -> List[Chapter]:
        """Get all chapters in a book with sections loaded."""
        result = await self.session.execute(
            select(Chapter)
            .options(selectinload(Chapter.sections))
            .where(Chapter.book_id == book_id)
            .order_by(Chapter.chapter_number)
        )
        return list(result.scalars().all())

    async def search_by_title(
        self,
        query: str,
        book_id: Optional[UUID] = None,
        limit: int = 20,
    ) -> List[Chapter]:
        """Search chapters by title."""
        stmt = select(Chapter).where(Chapter.title.ilike(f"%{query}%"))

        if book_id:
            stmt = stmt.where(Chapter.book_id == book_id)

        result = await self.session.execute(
            stmt.order_by(Chapter.chapter_number).limit(limit)
        )
        return list(result.scalars().all())
