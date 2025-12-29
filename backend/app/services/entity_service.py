"""Entity extraction and management service."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import Chunk, Entity
from app.services.extractor import ExtractedEntity, structure_extractor

logger = get_logger(__name__)


class EntityService:
    """Service for extracting and managing entities."""

    async def extract_entities_from_chunk(
        self,
        db: AsyncSession,
        chunk: Chunk,
        text: str,
    ) -> List[Entity]:
        """
        Extract entities from a chunk and save to database.

        Args:
            db: Database session
            chunk: Chunk model instance
            text: Text content to extract entities from

        Returns:
            List of created Entity instances
        """
        # Extract entities using structure extractor
        extracted = structure_extractor._extract_entities(text, max_entities=20)

        entities = []
        for ext in extracted:
            entity = Entity(
                name=ext.name,
                entity_type=ext.entity_type,
                description=ext.description,
                source_text=ext.source_text,
                source_position=ext.source_position,
                chunk_id=chunk.id,
            )
            db.add(entity)
            entities.append(entity)

        if entities:
            await db.flush()
            logger.debug(f"Extracted {len(entities)} entities from chunk {chunk.id}")

        return entities

    async def search_entities(
        self,
        db: AsyncSession,
        name: str,
        entity_type: Optional[str] = None,
        limit: int = 20,
    ) -> List[Entity]:
        """
        Search entities by name.

        Args:
            db: Database session
            name: Name to search for (partial match)
            entity_type: Optional entity type filter
            limit: Maximum results

        Returns:
            List of matching entities
        """
        query = select(Entity).where(Entity.name.ilike(f"%{name}%"))

        if entity_type:
            query = query.where(Entity.entity_type == entity_type)

        query = query.limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all())

    async def get_chunk_entities(
        self,
        db: AsyncSession,
        chunk_id: UUID,
    ) -> List[Entity]:
        """
        Get all entities for a chunk.

        Args:
            db: Database session
            chunk_id: Chunk ID

        Returns:
            List of entities
        """
        query = select(Entity).where(Entity.chunk_id == chunk_id)
        result = await db.execute(query)
        return list(result.scalars().all())


# Singleton instance
entity_service = EntityService()
