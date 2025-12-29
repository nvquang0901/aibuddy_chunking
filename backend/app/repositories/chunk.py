"""Chunk repository with versioning support."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunk import Chunk
from app.repositories.base import BaseRepository


class ChunkRepository(BaseRepository[Chunk]):
    """Repository for Chunk model with versioning support."""

    def __init__(self, session: AsyncSession):
        super().__init__(Chunk, session)

    async def get_active_by_section(self, section_id: UUID) -> List[Chunk]:
        """Get all active chunks in a section."""
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.is_active == True)
            .order_by(Chunk.chunk_index)
        )
        return list(result.scalars().all())

    async def get_all_versions(self, section_id: UUID, chunk_index: int) -> List[Chunk]:
        """Get all versions of a specific chunk."""
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.chunk_index == chunk_index)
            .order_by(Chunk.version.desc())
        )
        return list(result.scalars().all())

    async def get_by_strategy(
        self,
        section_id: UUID,
        strategy: str,
        active_only: bool = True,
    ) -> List[Chunk]:
        """Get chunks by strategy."""
        stmt = select(Chunk).where(Chunk.section_id == section_id)
        stmt = stmt.where(Chunk.strategy_used == strategy)

        if active_only:
            stmt = stmt.where(Chunk.is_active == True)

        result = await self.session.execute(stmt.order_by(Chunk.chunk_index))
        return list(result.scalars().all())

    async def deactivate_chunks(self, section_id: UUID) -> int:
        """Deactivate all chunks in a section (soft delete)."""
        result = await self.session.execute(
            update(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.is_active == True)
            .values(is_active=False)
        )
        await self.session.flush()
        return result.rowcount

    async def get_next_version(self, section_id: UUID, chunk_index: int) -> int:
        """Get next version number for a chunk."""
        result = await self.session.execute(
            select(func.max(Chunk.version))
            .where(Chunk.section_id == section_id)
            .where(Chunk.chunk_index == chunk_index)
        )
        max_version = result.scalar()
        return (max_version or 0) + 1

    async def create_new_version(
        self,
        section_id: UUID,
        chunk_index: int,
        content: str,
        token_count: int,
        strategy: str,
        **kwargs,
    ) -> Chunk:
        """Create a new version of a chunk."""
        # Deactivate current version
        await self.session.execute(
            update(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.chunk_index == chunk_index)
            .where(Chunk.is_active == True)
            .values(is_active=False)
        )

        # Get next version number
        version = await self.get_next_version(section_id, chunk_index)

        # Create new version
        return await self.create({
            "section_id": section_id,
            "chunk_index": chunk_index,
            "content": content,
            "token_count": token_count,
            "strategy_used": strategy,
            "version": version,
            "is_active": True,
            **kwargs,
        })

    async def rollback_to_version(
        self,
        section_id: UUID,
        chunk_index: int,
        version: int,
    ) -> Optional[Chunk]:
        """Rollback chunk to a specific version."""
        # Deactivate all versions
        await self.session.execute(
            update(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.chunk_index == chunk_index)
            .values(is_active=False)
        )

        # Activate the specified version
        await self.session.execute(
            update(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.chunk_index == chunk_index)
            .where(Chunk.version == version)
            .values(is_active=True)
        )

        await self.session.flush()

        # Return the activated chunk
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.section_id == section_id)
            .where(Chunk.chunk_index == chunk_index)
            .where(Chunk.version == version)
        )
        return result.scalar_one_or_none()

    async def count_by_strategy(self, section_id: Optional[UUID] = None) -> dict:
        """Get count of active chunks by strategy."""
        stmt = (
            select(Chunk.strategy_used, func.count(Chunk.id))
            .where(Chunk.is_active == True)
            .group_by(Chunk.strategy_used)
        )

        if section_id:
            stmt = stmt.where(Chunk.section_id == section_id)

        result = await self.session.execute(stmt)
        return {row[0]: row[1] for row in result.all()}

    async def get_chunks_for_embedding(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Chunk]:
        """Get active chunks for embedding generation."""
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.is_active == True)
            .order_by(Chunk.created_at)
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def search_content(
        self,
        query: str,
        section_id: Optional[UUID] = None,
        limit: int = 20,
    ) -> List[Chunk]:
        """Full-text search in chunk content."""
        stmt = (
            select(Chunk)
            .where(Chunk.is_active == True)
            .where(Chunk.content.ilike(f"%{query}%"))
        )

        if section_id:
            stmt = stmt.where(Chunk.section_id == section_id)

        result = await self.session.execute(stmt.limit(limit))
        return list(result.scalars().all())
