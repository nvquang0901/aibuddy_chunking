"""Section repository."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.section import Section
from app.repositories.base import BaseRepository


class SectionRepository(BaseRepository[Section]):
    """Repository for Section model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Section, session)

    async def get_by_chapter(self, chapter_id: UUID) -> List[Section]:
        """Get all sections in a chapter."""
        result = await self.session.execute(
            select(Section)
            .where(Section.chapter_id == chapter_id)
            .order_by(Section.section_number)
        )
        return list(result.scalars().all())

    async def get_by_chapter_and_number(
        self,
        chapter_id: UUID,
        section_number: int,
    ) -> Optional[Section]:
        """Get section by chapter and number."""
        result = await self.session.execute(
            select(Section)
            .where(Section.chapter_id == chapter_id)
            .where(Section.section_number == section_number)
        )
        return result.scalar_one_or_none()

    async def get_with_chunks(self, id: UUID) -> Optional[Section]:
        """Get section with active chunks loaded."""
        result = await self.session.execute(
            select(Section)
            .options(selectinload(Section.chunks))
            .where(Section.id == id)
        )
        return result.scalar_one_or_none()

    async def get_all_with_chunks(self, chapter_id: UUID) -> List[Section]:
        """Get all sections in a chapter with chunks loaded."""
        result = await self.session.execute(
            select(Section)
            .options(selectinload(Section.chunks))
            .where(Section.chapter_id == chapter_id)
            .order_by(Section.section_number)
        )
        return list(result.scalars().all())

    async def search_by_title(
        self,
        query: str,
        chapter_id: Optional[UUID] = None,
        limit: int = 20,
    ) -> List[Section]:
        """Search sections by title."""
        stmt = select(Section).where(Section.title.ilike(f"%{query}%"))

        if chapter_id:
            stmt = stmt.where(Section.chapter_id == chapter_id)

        result = await self.session.execute(
            stmt.order_by(Section.section_number).limit(limit)
        )
        return list(result.scalars().all())
