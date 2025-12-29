"""Re-chunking service with versioning support."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.repositories import (
    ChunkRepository,
    SectionRepository,
    ChapterRepository,
    BookRepository,
)
from app.services.chunker.strategies.factory import StrategyFactory
from app.services.embedding_pipeline import EmbeddingPipeline
from app.services.vector_store import vector_store

logger = get_logger(__name__)


class RechunkService:
    """Service for re-chunking content with different strategies."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.chunk_repo = ChunkRepository(session)
        self.section_repo = SectionRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.book_repo = BookRepository(session)
        self.embedding_pipeline = EmbeddingPipeline(session)

    async def rechunk_section(
        self,
        section_id: UUID,
        new_strategy: str,
        keep_old_versions: bool = True,
    ) -> Dict[str, Any]:
        """
        Re-chunk a section with a new strategy.

        Args:
            section_id: Section UUID
            new_strategy: New chunking strategy
            keep_old_versions: Whether to keep old chunk versions

        Returns:
            Summary of rechunking results
        """
        result = {
            "section_id": str(section_id),
            "strategy": new_strategy,
            "old_chunks": 0,
            "new_chunks": 0,
            "vectors_updated": 0,
        }

        # Get section with chunks
        section = await self.section_repo.get_with_chunks(section_id)
        if not section:
            result["error"] = "Section not found"
            return result

        # Get active chunks
        active_chunks = [c for c in section.chunks if c.is_active]
        result["old_chunks"] = len(active_chunks)

        # Get full content from active chunks
        full_content = "\n\n".join([c.content for c in active_chunks])

        if not full_content.strip():
            result["error"] = "No content to rechunk"
            return result

        # Deactivate old chunks (soft delete)
        if keep_old_versions:
            await self.chunk_repo.deactivate_chunks(section_id)
        else:
            # Delete old chunks and their vectors
            old_chunk_ids = [str(c.id) for c in active_chunks]
            if old_chunk_ids:
                try:
                    vector_store.delete("chunk", old_chunk_ids)
                except Exception as e:
                    logger.error(f"Failed to delete old vectors: {e}")

                for chunk in active_chunks:
                    await self.chunk_repo.delete(chunk.id)

        # Create new strategy
        strategy = StrategyFactory.create(new_strategy)

        # Build metadata
        metadata = {
            "section_id": str(section_id),
            "section_title": section.title,
        }

        # Re-chunk content
        chunk_data_list = strategy.chunk(full_content, metadata)

        # Create new chunks
        new_chunks = []
        for i, chunk_data in enumerate(chunk_data_list):
            chunk = await self.chunk_repo.create({
                "section_id": section_id,
                "chunk_index": i,
                "content": chunk_data.content,
                "token_count": chunk_data.token_count,
                "strategy_used": new_strategy,
                "version": 1,
                "is_active": True,
                "position_start": chunk_data.metadata.get("position_start"),
                "position_end": chunk_data.metadata.get("position_end"),
            })
            new_chunks.append(chunk)

        result["new_chunks"] = len(new_chunks)

        # Generate embeddings for new chunks
        embed_result = await self.embedding_pipeline.embed_chunks_batch(new_chunks)
        result["vectors_updated"] = embed_result.get("success", 0)

        await self.session.commit()

        logger.info(f"Rechunked section {section_id}: {result}")
        return result

    async def rechunk_chapter(
        self,
        chapter_id: UUID,
        new_strategy: str,
        keep_old_versions: bool = True,
    ) -> Dict[str, Any]:
        """Re-chunk all sections in a chapter."""
        result = {
            "chapter_id": str(chapter_id),
            "strategy": new_strategy,
            "sections_processed": 0,
            "total_old_chunks": 0,
            "total_new_chunks": 0,
        }

        chapter = await self.chapter_repo.get_with_sections(chapter_id)
        if not chapter:
            result["error"] = "Chapter not found"
            return result

        for section in chapter.sections:
            section_result = await self.rechunk_section(
                section.id, new_strategy, keep_old_versions
            )

            result["sections_processed"] += 1
            result["total_old_chunks"] += section_result.get("old_chunks", 0)
            result["total_new_chunks"] += section_result.get("new_chunks", 0)

        logger.info(f"Rechunked chapter {chapter_id}: {result}")
        return result

    async def rechunk_book(
        self,
        book_id: UUID,
        new_strategy: str,
        keep_old_versions: bool = True,
    ) -> Dict[str, Any]:
        """Re-chunk all content in a book."""
        result = {
            "book_id": str(book_id),
            "strategy": new_strategy,
            "chapters_processed": 0,
            "sections_processed": 0,
            "total_old_chunks": 0,
            "total_new_chunks": 0,
        }

        book = await self.book_repo.get_with_chapters(book_id)
        if not book:
            result["error"] = "Book not found"
            return result

        for chapter in book.chapters:
            chapter_result = await self.rechunk_chapter(
                chapter.id, new_strategy, keep_old_versions
            )

            result["chapters_processed"] += 1
            result["sections_processed"] += chapter_result.get("sections_processed", 0)
            result["total_old_chunks"] += chapter_result.get("total_old_chunks", 0)
            result["total_new_chunks"] += chapter_result.get("total_new_chunks", 0)

        logger.info(f"Rechunked book {book_id}: {result}")
        return result

    async def rollback_section(
        self,
        section_id: UUID,
        target_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Rollback section chunks to a previous version.

        Args:
            section_id: Section UUID
            target_version: Target version (None = previous version)

        Returns:
            Rollback result
        """
        result = {
            "section_id": str(section_id),
            "chunks_restored": 0,
        }

        # Get all chunks for this section
        chunks = await self.chunk_repo.get_active_by_section(section_id)

        if not chunks:
            result["error"] = "No active chunks found"
            return result

        # Get current version (from first chunk)
        current_version = chunks[0].version if chunks else 1

        if target_version is None:
            target_version = max(1, current_version - 1)

        # Rollback each unique chunk_index
        chunk_indices = set(c.chunk_index for c in chunks)

        for chunk_index in chunk_indices:
            rolled_back = await self.chunk_repo.rollback_to_version(
                section_id, chunk_index, target_version
            )
            if rolled_back:
                result["chunks_restored"] += 1

        # Re-generate embeddings for restored chunks
        restored_chunks = await self.chunk_repo.get_active_by_section(section_id)
        if restored_chunks:
            await self.embedding_pipeline.embed_chunks_batch(restored_chunks)

        await self.session.commit()

        result["target_version"] = target_version
        logger.info(f"Rolled back section {section_id} to version {target_version}")
        return result

    async def get_chunk_versions(
        self,
        section_id: UUID,
        chunk_index: int,
    ) -> List[Dict[str, Any]]:
        """Get all versions of a specific chunk."""
        chunks = await self.chunk_repo.get_all_versions(section_id, chunk_index)

        return [
            {
                "id": str(c.id),
                "version": c.version,
                "is_active": c.is_active,
                "strategy": c.strategy_used,
                "token_count": c.token_count,
                "created_at": c.created_at.isoformat(),
                "content_preview": c.content[:200] + "..." if len(c.content) > 200 else c.content,
            }
            for c in chunks
        ]

    async def compare_strategies(
        self,
        section_id: UUID,
        strategies: List[str],
    ) -> Dict[str, Any]:
        """
        Compare different chunking strategies on a section.

        Args:
            section_id: Section UUID
            strategies: List of strategies to compare

        Returns:
            Comparison results
        """
        section = await self.section_repo.get_with_chunks(section_id)
        if not section:
            return {"error": "Section not found"}

        # Get full content
        active_chunks = [c for c in section.chunks if c.is_active]
        full_content = "\n\n".join([c.content for c in active_chunks])

        if not full_content.strip():
            return {"error": "No content"}

        results = {
            "section_id": str(section_id),
            "content_length": len(full_content),
            "strategies": {},
        }

        metadata = {"section_id": str(section_id)}

        for strategy_name in strategies:
            try:
                strategy = StrategyFactory.create(strategy_name)
                chunks = strategy.chunk(full_content, metadata)

                results["strategies"][strategy_name] = {
                    "chunk_count": len(chunks),
                    "avg_token_count": (
                        sum(c.token_count for c in chunks) / len(chunks)
                        if chunks else 0
                    ),
                    "min_tokens": min(c.token_count for c in chunks) if chunks else 0,
                    "max_tokens": max(c.token_count for c in chunks) if chunks else 0,
                    "config": strategy.get_config(),
                }

            except Exception as e:
                results["strategies"][strategy_name] = {"error": str(e)}

        return results


async def get_rechunk_service(session: AsyncSession) -> RechunkService:
    """Factory function for rechunk service."""
    return RechunkService(session)
