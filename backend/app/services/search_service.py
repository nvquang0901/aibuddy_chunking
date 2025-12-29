"""Semantic search service."""

import time
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.search import SearchLevel, SearchResult
from app.repositories import (
    ChunkRepository,
    SectionRepository,
    ChapterRepository,
    BookRepository,
    GradeRepository,
    SeriesRepository,
)
from app.services.embedder import embedding_service
from app.services.vector_store import vector_store

logger = get_logger(__name__)


class SearchService:
    """Service for semantic search across the book collection."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.chunk_repo = ChunkRepository(session)
        self.section_repo = SectionRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.book_repo = BookRepository(session)
        self.grade_repo = GradeRepository(session)
        self.series_repo = SeriesRepository(session)

    async def search(
        self,
        query: str,
        level: Optional[SearchLevel] = None,
        series_id: Optional[UUID] = None,
        grade_id: Optional[UUID] = None,
        book_id: Optional[UUID] = None,
        chapter_id: Optional[UUID] = None,
        strategy: Optional[str] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        Perform semantic search across the book collection.

        Args:
            query: Search query text
            level: Search level (defaults to chunk)
            series_id/grade_id/book_id/chapter_id: Filter by hierarchy
            strategy: Filter by chunking strategy
            limit: Maximum results

        Returns:
            Search results with metadata
        """
        start_time = time.time()

        # Default to chunk level
        search_level = level or SearchLevel.CHUNK
        collection = search_level.value

        # Generate query embedding
        query_vector = embedding_service.embed(query)[0].tolist()

        # Build filter conditions
        filter_conditions = {}

        if series_id:
            filter_conditions["series_id"] = str(series_id)
        if grade_id:
            filter_conditions["grade_id"] = str(grade_id)
        if book_id:
            filter_conditions["book_id"] = str(book_id)
        if chapter_id:
            filter_conditions["chapter_id"] = str(chapter_id)
        if strategy:
            filter_conditions["strategy"] = strategy

        # Perform vector search
        raw_results = vector_store.search(
            collection=collection,
            query_vector=query_vector,
            limit=limit,
            filter_conditions=filter_conditions if filter_conditions else None,
        )

        # Transform results
        results = []
        for r in raw_results:
            payload = r.get("payload", {})

            result = SearchResult(
                id=UUID(r["id"]),
                level=search_level,
                content=payload.get("content", ""),
                score=r["score"],
                series_code=payload.get("series_code"),
                grade_number=payload.get("grade_number"),
                book_title=payload.get("book_title"),
                chapter_title=payload.get("chapter_title"),
                section_title=payload.get("section_title"),
                page_number=payload.get("page_number"),
                semantic_topic=payload.get("semantic_topic"),
            )
            results.append(result)

        elapsed_ms = (time.time() - start_time) * 1000

        return {
            "query": query,
            "level": search_level,
            "results": results,
            "total": len(results),
            "search_time_ms": round(elapsed_ms, 2),
        }

    async def search_chunks(
        self,
        query: str,
        top_k: int = 5,
        filter_conditions: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant chunks for RAG context.

        Args:
            query: Query text
            top_k: Number of results
            filter_conditions: Optional filters

        Returns:
            List of chunk results with full metadata
        """
        query_vector = embedding_service.embed(query)[0].tolist()

        results = vector_store.search(
            collection="chunk",
            query_vector=query_vector,
            limit=top_k,
            filter_conditions=filter_conditions,
        )

        return results

    async def search_with_context_expansion(
        self,
        query: str,
        top_k: int = 5,
        expand_to_section: bool = False,
        filter_conditions: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search and optionally expand to include surrounding context.

        Args:
            query: Query text
            top_k: Number of results
            expand_to_section: Include full section content
            filter_conditions: Optional filters

        Returns:
            Enhanced results with context
        """
        # Get initial results
        results = await self.search_chunks(query, top_k, filter_conditions)

        if not expand_to_section:
            return results

        # Expand each result to include section context
        expanded_results = []

        for r in results:
            payload = r.get("payload", {})
            section_id = payload.get("section_id")

            if section_id:
                # Get all chunks in this section
                section_chunks = await self.chunk_repo.get_active_by_section(
                    UUID(section_id)
                )

                # Combine chunk contents
                full_content = "\n\n".join([c.content for c in section_chunks])

                r["expanded_content"] = full_content
                r["chunk_count"] = len(section_chunks)

            expanded_results.append(r)

        return expanded_results

    async def get_entity_context(
        self,
        level: SearchLevel,
        entity_id: UUID,
    ) -> Dict[str, Any]:
        """
        Get full context for an entity at any hierarchy level.

        Args:
            level: Hierarchy level
            entity_id: Entity UUID

        Returns:
            Entity context with content
        """
        context = {"level": level, "entity_id": str(entity_id)}

        if level == SearchLevel.SERIES:
            series = await self.series_repo.get_with_grades(entity_id)
            if series:
                context["name"] = series.name
                context["code"] = series.code
                context["description"] = series.description
                context["grade_count"] = len(series.grades)

        elif level == SearchLevel.GRADE:
            grade = await self.grade_repo.get_with_books(entity_id)
            if grade:
                context["name"] = grade.name
                context["grade_number"] = grade.grade_number
                context["book_count"] = len(grade.books)

        elif level == SearchLevel.BOOK:
            book = await self.book_repo.get_with_chapters(entity_id)
            if book:
                context["title"] = book.title
                context["book_type"] = book.book_type
                context["chapter_count"] = len(book.chapters)
                context["summary"] = book.summary

        elif level == SearchLevel.CHAPTER:
            chapter = await self.chapter_repo.get_with_sections(entity_id)
            if chapter:
                context["title"] = chapter.title
                context["chapter_number"] = chapter.chapter_number
                context["section_count"] = len(chapter.sections)

        elif level == SearchLevel.SECTION:
            section = await self.section_repo.get_with_chunks(entity_id)
            if section:
                context["title"] = section.title
                context["section_number"] = section.section_number
                active_chunks = [c for c in section.chunks if c.is_active]
                context["chunk_count"] = len(active_chunks)
                context["content"] = "\n\n".join([c.content for c in active_chunks])

        elif level == SearchLevel.CHUNK:
            chunk = await self.chunk_repo.get(entity_id)
            if chunk:
                context["content"] = chunk.content
                context["token_count"] = chunk.token_count
                context["strategy"] = chunk.strategy_used
                context["version"] = chunk.version

        return context


async def get_search_service(session: AsyncSession) -> SearchService:
    """Factory function for search service."""
    return SearchService(session)
