"""Hierarchy browsing service."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.repositories import (
    SeriesRepository,
    GradeRepository,
    BookRepository,
    ChapterRepository,
    SectionRepository,
    ChunkRepository,
    EntityRepository,
)

logger = get_logger(__name__)


class HierarchyService:
    """Service for browsing the book hierarchy."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.series_repo = SeriesRepository(session)
        self.grade_repo = GradeRepository(session)
        self.book_repo = BookRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.section_repo = SectionRepository(session)
        self.chunk_repo = ChunkRepository(session)
        self.entity_repo = EntityRepository(session)

    # Series methods
    async def list_series(self) -> List[Dict[str, Any]]:
        """List all series."""
        series_list = await self.series_repo.get_all_with_grades()
        return [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "description": s.description,
                "summary": s.summary,
                "created_at": s.created_at,
            }
            for s in series_list
        ]

    async def get_series(self, series_id: UUID) -> Optional[Dict[str, Any]]:
        """Get series details with counts."""
        series = await self.series_repo.get_with_grades(series_id)
        if not series:
            return None

        # Count books and chunks
        books_count = 0
        total_chunks = 0

        for grade in series.grades:
            grade_with_books = await self.grade_repo.get_with_books(grade.id)
            if grade_with_books:
                books_count += len(grade_with_books.books)

                for book in grade_with_books.books:
                    book_with_chapters = await self.book_repo.get_with_chapters(book.id)
                    if book_with_chapters:
                        for chapter in book_with_chapters.chapters:
                            sections = await self.section_repo.get_by_chapter(chapter.id)
                            for section in sections:
                                chunks = await self.chunk_repo.get_active_by_section(section.id)
                                total_chunks += len(chunks)

        return {
            "id": series.id,
            "code": series.code,
            "name": series.name,
            "description": series.description,
            "summary": series.summary,
            "created_at": series.created_at,
            "grades_count": len(series.grades),
            "books_count": books_count,
            "total_chunks": total_chunks,
        }

    async def list_series_grades(self, series_id: UUID) -> List[Dict[str, Any]]:
        """List all grades in a series."""
        grades = await self.grade_repo.get_by_series(series_id)
        return [
            {
                "id": g.id,
                "series_id": g.series_id,
                "grade_number": g.grade_number,
                "name": g.name,
                "summary": g.summary,
                "created_at": g.created_at,
            }
            for g in grades
        ]

    # Grade methods
    async def get_grade(self, grade_id: UUID) -> Optional[Dict[str, Any]]:
        """Get grade details with counts."""
        grade = await self.grade_repo.get_with_books(grade_id)
        if not grade:
            return None

        series = await self.series_repo.get(grade.series_id)

        total_chapters = 0
        total_chunks = 0

        for book in grade.books:
            book_with_chapters = await self.book_repo.get_with_chapters(book.id)
            if book_with_chapters:
                total_chapters += len(book_with_chapters.chapters)

                for chapter in book_with_chapters.chapters:
                    sections = await self.section_repo.get_by_chapter(chapter.id)
                    for section in sections:
                        chunks = await self.chunk_repo.get_active_by_section(section.id)
                        total_chunks += len(chunks)

        return {
            "id": grade.id,
            "series_id": grade.series_id,
            "grade_number": grade.grade_number,
            "name": grade.name,
            "summary": grade.summary,
            "created_at": grade.created_at,
            "series_code": series.code if series else None,
            "books_count": len(grade.books),
            "total_chapters": total_chapters,
            "total_chunks": total_chunks,
        }

    async def list_grade_books(self, grade_id: UUID) -> List[Dict[str, Any]]:
        """List all books in a grade."""
        books = await self.book_repo.get_by_grade(grade_id)
        return [
            {
                "id": b.id,
                "grade_id": b.grade_id,
                "title": b.title,
                "author": b.author,
                "book_type": b.book_type,
                "total_pages": b.total_pages,
                "file_path": b.file_path,
                "processing_status": b.processing_status,
                "created_at": b.created_at,
            }
            for b in books
        ]

    # Chapter methods
    async def list_book_chapters(self, book_id: UUID) -> List[Dict[str, Any]]:
        """List all chapters in a book."""
        chapters = await self.chapter_repo.get_by_book(book_id)
        return [
            {
                "id": c.id,
                "book_id": c.book_id,
                "chapter_number": c.chapter_number,
                "title": c.title,
                "start_page": c.start_page,
                "end_page": c.end_page,
                "created_at": c.created_at,
            }
            for c in chapters
        ]

    async def get_chapter(self, chapter_id: UUID) -> Optional[Dict[str, Any]]:
        """Get chapter details with sections count."""
        chapter = await self.chapter_repo.get_with_sections(chapter_id)
        if not chapter:
            return None

        chunks_count = 0
        for section in chapter.sections:
            chunks = await self.chunk_repo.get_active_by_section(section.id)
            chunks_count += len(chunks)

        return {
            "id": chapter.id,
            "book_id": chapter.book_id,
            "chapter_number": chapter.chapter_number,
            "title": chapter.title,
            "start_page": chapter.start_page,
            "end_page": chapter.end_page,
            "created_at": chapter.created_at,
            "summary": chapter.summary,
            "sections_count": len(chapter.sections),
            "chunks_count": chunks_count,
        }

    async def list_chapter_sections(self, chapter_id: UUID) -> List[Dict[str, Any]]:
        """List all sections in a chapter."""
        sections = await self.section_repo.get_by_chapter(chapter_id)
        return [
            {
                "id": s.id,
                "chapter_id": s.chapter_id,
                "section_number": s.section_number,
                "title": s.title,
                "start_page": s.start_page,
                "end_page": s.end_page,
                "created_at": s.created_at,
            }
            for s in sections
        ]

    # Section methods
    async def get_section(self, section_id: UUID) -> Optional[Dict[str, Any]]:
        """Get section details with content."""
        section = await self.section_repo.get_with_chunks(section_id)
        if not section:
            return None

        active_chunks = [c for c in section.chunks if c.is_active]
        content = "\n\n".join([c.content for c in active_chunks])

        return {
            "id": section.id,
            "chapter_id": section.chapter_id,
            "section_number": section.section_number,
            "title": section.title,
            "start_page": section.start_page,
            "end_page": section.end_page,
            "created_at": section.created_at,
            "content": content,
            "chunks_count": len(active_chunks),
        }

    async def list_section_chunks(
        self,
        section_id: UUID,
        version: Optional[int] = None,
        include_inactive: bool = False,
    ) -> List[Dict[str, Any]]:
        """List all chunks in a section."""
        if include_inactive:
            from sqlalchemy import select
            from app.db.models import Chunk

            result = await self.session.execute(
                select(Chunk)
                .where(Chunk.section_id == section_id)
                .order_by(Chunk.chunk_index, Chunk.version.desc())
            )
            chunks = list(result.scalars().all())
        else:
            chunks = await self.chunk_repo.get_active_by_section(section_id)

        if version:
            chunks = [c for c in chunks if c.version == version]

        return [
            {
                "id": c.id,
                "section_id": c.section_id,
                "chunk_index": c.chunk_index,
                "content": c.content,
                "token_count": c.token_count,
                "semantic_topic": c.semantic_topic,
                "strategy_used": c.strategy_used,
                "version": c.version,
                "is_active": c.is_active,
                "position_start": c.position_start,
                "position_end": c.position_end,
                "created_at": c.created_at,
            }
            for c in chunks
        ]

    # Entity methods
    async def search_entities(
        self,
        name: str,
        entity_type: Optional[str] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Search entities by name."""
        entities = await self.entity_repo.search_by_name(name, entity_type, limit)
        return [
            {
                "id": e.id,
                "chunk_id": e.chunk_id,
                "name": e.name,
                "entity_type": e.entity_type,
                "description": e.description,
                "source_text": e.source_text,
                "source_position": e.source_position,
                "created_at": e.created_at,
            }
            for e in entities
        ]

    async def get_chunk_entities(self, chunk_id: UUID) -> List[Dict[str, Any]]:
        """Get all entities in a chunk."""
        entities = await self.entity_repo.get_by_chunk(chunk_id)
        return [
            {
                "id": e.id,
                "chunk_id": e.chunk_id,
                "name": e.name,
                "entity_type": e.entity_type,
                "description": e.description,
                "source_text": e.source_text,
                "source_position": e.source_position,
                "created_at": e.created_at,
            }
            for e in entities
        ]


async def get_hierarchy_service(session: AsyncSession) -> HierarchyService:
    """Factory function for hierarchy service."""
    return HierarchyService(session)
