"""Cleanup service for cascade deletion of vectors and database records."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import Book, Chapter, Section, Chunk
from app.repositories import (
    BookRepository,
    ChapterRepository,
    SectionRepository,
    ChunkRepository,
)
from app.services.vector_store import vector_store

logger = get_logger(__name__)


class CleanupService:
    """Service for cleaning up vectors and database records."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.book_repo = BookRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.section_repo = SectionRepository(session)
        self.chunk_repo = ChunkRepository(session)

    async def delete_book_cascade(self, book_id: UUID) -> dict:
        """
        Delete a book and all associated data including vectors.

        Args:
            book_id: Book UUID

        Returns:
            Summary of deleted items
        """
        stats = {
            "chapters": 0,
            "sections": 0,
            "chunks": 0,
            "vectors_deleted": 0,
        }

        # Get book with chapters
        book = await self.book_repo.get_with_chapters(book_id)
        if not book:
            logger.warning(f"Book {book_id} not found")
            return stats

        # Collect all chunk IDs for vector deletion
        chunk_ids = []

        for chapter in book.chapters:
            stats["chapters"] += 1
            chapter_with_sections = await self.chapter_repo.get_with_sections(chapter.id)

            if chapter_with_sections:
                for section in chapter_with_sections.sections:
                    stats["sections"] += 1
                    chunks = await self.chunk_repo.get_active_by_section(section.id)

                    for chunk in chunks:
                        chunk_ids.append(str(chunk.id))
                        stats["chunks"] += 1

        # Delete vectors from Qdrant
        if chunk_ids:
            try:
                vector_store.delete("chunk", chunk_ids)
                stats["vectors_deleted"] = len(chunk_ids)
                logger.info(f"Deleted {len(chunk_ids)} vectors for book {book_id}")
            except Exception as e:
                logger.error(f"Failed to delete vectors for book {book_id}: {e}")

        # Delete book from database (cascades to chapters, sections, chunks)
        await self.book_repo.delete(book_id)
        await self.session.commit()

        logger.info(f"Deleted book {book_id} with cascade: {stats}")
        return stats

    async def delete_chapter_cascade(self, chapter_id: UUID) -> dict:
        """Delete a chapter and all associated data including vectors."""
        stats = {
            "sections": 0,
            "chunks": 0,
            "vectors_deleted": 0,
        }

        chapter = await self.chapter_repo.get_with_sections(chapter_id)
        if not chapter:
            logger.warning(f"Chapter {chapter_id} not found")
            return stats

        chunk_ids = []

        for section in chapter.sections:
            stats["sections"] += 1
            chunks = await self.chunk_repo.get_active_by_section(section.id)

            for chunk in chunks:
                chunk_ids.append(str(chunk.id))
                stats["chunks"] += 1

        # Delete vectors from Qdrant
        if chunk_ids:
            try:
                vector_store.delete("chunk", chunk_ids)
                stats["vectors_deleted"] = len(chunk_ids)
            except Exception as e:
                logger.error(f"Failed to delete vectors for chapter {chapter_id}: {e}")

        # Delete chapter from database
        await self.chapter_repo.delete(chapter_id)
        await self.session.commit()

        logger.info(f"Deleted chapter {chapter_id} with cascade: {stats}")
        return stats

    async def delete_section_cascade(self, section_id: UUID) -> dict:
        """Delete a section and all associated data including vectors."""
        stats = {
            "chunks": 0,
            "vectors_deleted": 0,
        }

        chunks = await self.chunk_repo.get_active_by_section(section_id)
        chunk_ids = [str(chunk.id) for chunk in chunks]
        stats["chunks"] = len(chunk_ids)

        # Delete vectors from Qdrant
        if chunk_ids:
            try:
                vector_store.delete("chunk", chunk_ids)
                stats["vectors_deleted"] = len(chunk_ids)
            except Exception as e:
                logger.error(f"Failed to delete vectors for section {section_id}: {e}")

        # Delete section from database
        await self.section_repo.delete(section_id)
        await self.session.commit()

        logger.info(f"Deleted section {section_id} with cascade: {stats}")
        return stats

    async def delete_chunks_by_filter(
        self,
        book_id: Optional[UUID] = None,
        chapter_id: Optional[UUID] = None,
        section_id: Optional[UUID] = None,
    ) -> dict:
        """Delete chunks and vectors by filter."""
        stats = {"chunks_deleted": 0, "vectors_deleted": 0}

        filter_conditions = {}

        if book_id:
            filter_conditions["book_id"] = str(book_id)
        if chapter_id:
            filter_conditions["chapter_id"] = str(chapter_id)
        if section_id:
            filter_conditions["section_id"] = str(section_id)

        if not filter_conditions:
            logger.warning("No filter conditions provided")
            return stats

        # Delete vectors from Qdrant by filter
        try:
            vector_store.delete_by_filter("chunk", filter_conditions)
            logger.info(f"Deleted vectors with filter: {filter_conditions}")
        except Exception as e:
            logger.error(f"Failed to delete vectors by filter: {e}")

        return stats

    async def cleanup_orphaned_vectors(self) -> dict:
        """
        Find and delete vectors that don't have corresponding database records.

        Returns:
            Summary of cleanup
        """
        stats = {"orphaned_vectors_deleted": 0}

        # This would require querying Qdrant for all vectors and checking
        # against the database. For large datasets, this should be done
        # in batches or as a background job.

        logger.info("Orphaned vector cleanup would run here (not implemented for performance)")
        return stats

    async def cleanup_inactive_chunks(self, days_old: int = 30) -> dict:
        """
        Delete old inactive chunks (soft-deleted chunks past retention period).

        Args:
            days_old: Number of days after which inactive chunks should be deleted

        Returns:
            Summary of cleanup
        """
        from datetime import datetime, timedelta
        from sqlalchemy import delete, and_

        stats = {"chunks_deleted": 0}

        cutoff = datetime.utcnow() - timedelta(days=days_old)

        # Delete old inactive chunks
        result = await self.session.execute(
            delete(Chunk)
            .where(and_(
                Chunk.is_active == False,
                Chunk.created_at < cutoff,
            ))
        )

        stats["chunks_deleted"] = result.rowcount
        await self.session.commit()

        logger.info(f"Deleted {stats['chunks_deleted']} inactive chunks older than {days_old} days")
        return stats


async def get_cleanup_service(session: AsyncSession) -> CleanupService:
    """Factory function for cleanup service."""
    return CleanupService(session)
