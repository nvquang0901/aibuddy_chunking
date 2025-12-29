"""Embedding pipeline service for processing chunks and storing vectors."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import Chunk, Section, Chapter, Book, Grade, Series
from app.repositories import (
    ChunkRepository,
    SectionRepository,
    ChapterRepository,
    BookRepository,
    GradeRepository,
    SeriesRepository,
)
from app.services.embedder import embedding_service
from app.services.vector_store import vector_store, COLLECTION_NAMES

logger = get_logger(__name__)


class EmbeddingPipeline:
    """Pipeline for embedding and storing hierarchical content."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.chunk_repo = ChunkRepository(session)
        self.section_repo = SectionRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.book_repo = BookRepository(session)
        self.grade_repo = GradeRepository(session)
        self.series_repo = SeriesRepository(session)

    async def embed_chunk(self, chunk: Chunk) -> Dict[str, Any]:
        """
        Generate embedding for a single chunk and store in Qdrant.

        Args:
            chunk: Chunk model instance

        Returns:
            Result with chunk ID and status
        """
        try:
            # Generate embedding
            embedding = embedding_service.embed(chunk.content)[0].tolist()

            # Get hierarchy context
            section = await self.section_repo.get(chunk.section_id)
            chapter = await self.chapter_repo.get(section.chapter_id) if section else None
            book = await self.book_repo.get(chapter.book_id) if chapter else None
            grade = await self.grade_repo.get(book.grade_id) if book else None
            series = await self.series_repo.get(grade.series_id) if grade else None

            # Build payload with full hierarchy
            payload = {
                "chunk_id": str(chunk.id),
                "content": chunk.content[:500],  # Store truncated content
                "token_count": chunk.token_count,
                "strategy": chunk.strategy_used,
                "version": chunk.version,
                "chunk_index": chunk.chunk_index,
            }

            if section:
                payload["section_id"] = str(section.id)
                payload["section_title"] = section.title

            if chapter:
                payload["chapter_id"] = str(chapter.id)
                payload["chapter_title"] = chapter.title
                payload["chapter_number"] = chapter.chapter_number

            if book:
                payload["book_id"] = str(book.id)
                payload["book_title"] = book.title
                payload["book_type"] = book.book_type

            if grade:
                payload["grade_id"] = str(grade.id)
                payload["grade_number"] = grade.grade_number

            if series:
                payload["series_id"] = str(series.id)
                payload["series_code"] = series.code
                payload["series_name"] = series.name

            # Upsert to Qdrant
            vector_store.upsert(
                collection="chunk",
                id=str(chunk.id),
                vector=embedding,
                payload=payload,
            )

            return {"chunk_id": str(chunk.id), "status": "success"}

        except Exception as e:
            logger.error(f"Failed to embed chunk {chunk.id}: {e}")
            return {"chunk_id": str(chunk.id), "status": "error", "error": str(e)}

    async def embed_chunks_batch(
        self,
        chunks: List[Chunk],
        batch_size: int = 32,
    ) -> Dict[str, Any]:
        """
        Generate embeddings for multiple chunks and store in Qdrant.

        Args:
            chunks: List of Chunk model instances
            batch_size: Embedding batch size

        Returns:
            Summary of results
        """
        if not chunks:
            return {"total": 0, "success": 0, "errors": 0}

        results = {"total": len(chunks), "success": 0, "errors": 0, "details": []}

        # Process in batches
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            contents = [chunk.content for chunk in batch]

            try:
                # Generate embeddings for batch
                embeddings = embedding_service.embed(contents)

                # Prepare points for Qdrant
                points = []

                for j, chunk in enumerate(batch):
                    section = await self.section_repo.get(chunk.section_id)
                    chapter = await self.chapter_repo.get(section.chapter_id) if section else None
                    book = await self.book_repo.get(chapter.book_id) if chapter else None
                    grade = await self.grade_repo.get(book.grade_id) if book else None
                    series = await self.series_repo.get(grade.series_id) if grade else None

                    payload = {
                        "chunk_id": str(chunk.id),
                        "content": chunk.content[:500],
                        "token_count": chunk.token_count,
                        "strategy": chunk.strategy_used,
                        "version": chunk.version,
                        "chunk_index": chunk.chunk_index,
                    }

                    if section:
                        payload["section_id"] = str(section.id)
                        payload["section_title"] = section.title or ""

                    if chapter:
                        payload["chapter_id"] = str(chapter.id)
                        payload["chapter_title"] = chapter.title or ""
                        payload["chapter_number"] = chapter.chapter_number

                    if book:
                        payload["book_id"] = str(book.id)
                        payload["book_title"] = book.title or ""
                        payload["book_type"] = book.book_type

                    if grade:
                        payload["grade_id"] = str(grade.id)
                        payload["grade_number"] = grade.grade_number

                    if series:
                        payload["series_id"] = str(series.id)
                        payload["series_code"] = series.code
                        payload["series_name"] = series.name

                    points.append({
                        "id": str(chunk.id),
                        "vector": embeddings[j].tolist(),
                        "payload": payload,
                    })

                # Upsert batch to Qdrant
                vector_store.upsert_batch("chunk", points)
                results["success"] += len(batch)

                logger.debug(f"Embedded batch {i // batch_size + 1}: {len(batch)} chunks")

            except Exception as e:
                logger.error(f"Failed to embed batch starting at {i}: {e}")
                results["errors"] += len(batch)
                results["details"].append({
                    "batch_start": i,
                    "error": str(e),
                })

        return results

    async def embed_section(self, section_id: UUID) -> Dict[str, Any]:
        """Embed all active chunks in a section."""
        chunks = await self.chunk_repo.get_active_by_section(section_id)
        return await self.embed_chunks_batch(chunks)

    async def embed_chapter(self, chapter_id: UUID) -> Dict[str, Any]:
        """Embed all active chunks in a chapter."""
        all_chunks = []

        sections = await self.section_repo.get_by_chapter(chapter_id)
        for section in sections:
            chunks = await self.chunk_repo.get_active_by_section(section.id)
            all_chunks.extend(chunks)

        return await self.embed_chunks_batch(all_chunks)

    async def embed_book(self, book_id: UUID) -> Dict[str, Any]:
        """Embed all active chunks in a book."""
        all_chunks = []

        book = await self.book_repo.get_with_chapters(book_id)
        if not book:
            return {"error": "Book not found"}

        for chapter in book.chapters:
            sections = await self.section_repo.get_by_chapter(chapter.id)
            for section in sections:
                chunks = await self.chunk_repo.get_active_by_section(section.id)
                all_chunks.extend(chunks)

        result = await self.embed_chunks_batch(all_chunks)
        logger.info(f"Embedded book {book_id}: {result}")
        return result

    async def reembed_by_strategy(
        self,
        strategy: str,
        section_id: Optional[UUID] = None,
    ) -> Dict[str, Any]:
        """Re-embed chunks that used a specific strategy."""
        if section_id:
            chunks = await self.chunk_repo.get_by_strategy(section_id, strategy)
        else:
            # Would need pagination for full reindex
            chunks = []
            logger.warning("Full strategy reindex not implemented")

        return await self.embed_chunks_batch(chunks)

    async def embed_hierarchy_summary(
        self,
        level: str,
        id: UUID,
        summary: str,
    ) -> Dict[str, Any]:
        """
        Embed a summary for a hierarchy level.

        Args:
            level: One of 'series', 'grade', 'book', 'chapter', 'section'
            id: UUID of the entity
            summary: Summary text to embed

        Returns:
            Result status
        """
        try:
            embedding = embedding_service.embed(summary)[0].tolist()

            payload = {
                f"{level}_id": str(id),
                "content": summary[:1000],
                "type": "summary",
            }

            vector_store.upsert(
                collection=level,
                id=str(id),
                vector=embedding,
                payload=payload,
            )

            return {"status": "success", "level": level, "id": str(id)}

        except Exception as e:
            logger.error(f"Failed to embed {level} summary: {e}")
            return {"status": "error", "error": str(e)}


async def get_embedding_pipeline(session: AsyncSession) -> EmbeddingPipeline:
    """Factory function for embedding pipeline."""
    return EmbeddingPipeline(session)
