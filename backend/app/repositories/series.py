"""Series repository."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.series import Series
from app.repositories.base import BaseRepository


class SeriesRepository(BaseRepository[Series]):
    """Repository for Series model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Series, session)

    async def get_by_code(self, code: str) -> Optional[Series]:
        """Get series by code."""
        result = await self.session.execute(
            select(Series).where(Series.code == code)
        )
        return result.scalar_one_or_none()

    async def get_with_grades(self, id) -> Optional[Series]:
        """Get series with grades loaded."""
        result = await self.session.execute(
            select(Series)
            .options(selectinload(Series.grades))
            .where(Series.id == id)
        )
        return result.scalar_one_or_none()

    async def get_all_with_grades(self) -> List[Series]:
        """Get all series with grades loaded."""
        result = await self.session.execute(
            select(Series)
            .options(selectinload(Series.grades))
            .order_by(Series.code)
        )
        return list(result.scalars().all())

    async def update_summary(self, id, summary: str) -> Optional[Series]:
        """Update series summary."""
        return await self.update(id, {"summary": summary})
