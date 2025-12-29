"""Grade repository."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.grade import Grade
from app.repositories.base import BaseRepository


class GradeRepository(BaseRepository[Grade]):
    """Repository for Grade model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Grade, session)

    async def get_by_series(self, series_id: UUID) -> List[Grade]:
        """Get all grades in a series."""
        result = await self.session.execute(
            select(Grade)
            .where(Grade.series_id == series_id)
            .order_by(Grade.grade_number)
        )
        return list(result.scalars().all())

    async def get_by_series_and_number(
        self,
        series_id: UUID,
        grade_number: int,
    ) -> Optional[Grade]:
        """Get grade by series and number."""
        result = await self.session.execute(
            select(Grade)
            .where(Grade.series_id == series_id)
            .where(Grade.grade_number == grade_number)
        )
        return result.scalar_one_or_none()

    async def get_with_books(self, id: UUID) -> Optional[Grade]:
        """Get grade with books loaded."""
        result = await self.session.execute(
            select(Grade)
            .options(selectinload(Grade.books))
            .where(Grade.id == id)
        )
        return result.scalar_one_or_none()

    async def get_all_with_books(self, series_id: UUID) -> List[Grade]:
        """Get all grades in a series with books loaded."""
        result = await self.session.execute(
            select(Grade)
            .options(selectinload(Grade.books))
            .where(Grade.series_id == series_id)
            .order_by(Grade.grade_number)
        )
        return list(result.scalars().all())
