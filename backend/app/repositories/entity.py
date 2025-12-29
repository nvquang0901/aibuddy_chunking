"""Entity repository."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entity import Entity
from app.repositories.base import BaseRepository


class EntityRepository(BaseRepository[Entity]):
    """Repository for Entity model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Entity, session)

    async def get_by_chunk(self, chunk_id: UUID) -> List[Entity]:
        """Get all entities in a chunk."""
        result = await self.session.execute(
            select(Entity)
            .where(Entity.chunk_id == chunk_id)
            .order_by(Entity.entity_type, Entity.name)
        )
        return list(result.scalars().all())

    async def get_by_type(
        self,
        entity_type: str,
        limit: int = 100,
    ) -> List[Entity]:
        """Get entities by type."""
        result = await self.session.execute(
            select(Entity)
            .where(Entity.entity_type == entity_type)
            .order_by(Entity.name)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_name(
        self,
        name: str,
        entity_type: Optional[str] = None,
    ) -> List[Entity]:
        """Get entities by name (exact match)."""
        stmt = select(Entity).where(Entity.name == name)

        if entity_type:
            stmt = stmt.where(Entity.entity_type == entity_type)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def search_by_name(
        self,
        query: str,
        entity_type: Optional[str] = None,
        limit: int = 50,
    ) -> List[Entity]:
        """Search entities by name (partial match)."""
        stmt = select(Entity).where(Entity.name.ilike(f"%{query}%"))

        if entity_type:
            stmt = stmt.where(Entity.entity_type == entity_type)

        result = await self.session.execute(stmt.limit(limit))
        return list(result.scalars().all())

    async def get_unique_names(
        self,
        entity_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[str]:
        """Get unique entity names."""
        stmt = select(Entity.name).distinct()

        if entity_type:
            stmt = stmt.where(Entity.entity_type == entity_type)

        result = await self.session.execute(stmt.limit(limit))
        return [row[0] for row in result.all()]

    async def count_by_type(self) -> dict:
        """Get count of entities by type."""
        result = await self.session.execute(
            select(Entity.entity_type, func.count(Entity.id))
            .group_by(Entity.entity_type)
        )
        return {row[0]: row[1] for row in result.all()}

    async def get_related_chunks(self, name: str) -> List[UUID]:
        """Get chunk IDs containing a specific entity."""
        result = await self.session.execute(
            select(Entity.chunk_id)
            .where(Entity.name.ilike(f"%{name}%"))
            .distinct()
        )
        return [row[0] for row in result.all()]
