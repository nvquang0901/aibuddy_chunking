"""Summary generation service."""

import asyncio
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.models.search import SearchLevel, SummaryLength
from app.repositories import (
    ChunkRepository,
    SectionRepository,
    ChapterRepository,
    BookRepository,
    GradeRepository,
    SeriesRepository,
)

logger = get_logger(__name__)


# Word counts for summary lengths
LENGTH_WORDS = {
    SummaryLength.SHORT: 100,
    SummaryLength.MEDIUM: 300,
    SummaryLength.LONG: 500,
}


SUMMARY_PROMPT_TEMPLATE = """Hãy tóm tắt nội dung sau đây bằng tiếng Việt trong khoảng {word_count} từ.
Tập trung vào các ý chính và thông tin quan trọng.

Nội dung:
{content}

Tóm tắt:"""


class SummaryService:
    """Service for generating summaries at different hierarchy levels."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.chunk_repo = ChunkRepository(session)
        self.section_repo = SectionRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.book_repo = BookRepository(session)
        self.grade_repo = GradeRepository(session)
        self.series_repo = SeriesRepository(session)
        self._llm_client = None

    def _get_llm_client(self):
        """Get LLM client for summary generation."""
        if self._llm_client is None:
            try:
                from openai import AsyncOpenAI
                self._llm_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            except ImportError:
                logger.warning("OpenAI not available, summaries will be extractive")
        return self._llm_client

    async def generate_summary(
        self,
        level: SearchLevel,
        entity_id: UUID,
        length: SummaryLength = SummaryLength.MEDIUM,
    ) -> Dict[str, Any]:
        """
        Generate a summary for any hierarchy level.

        Args:
            level: Hierarchy level
            entity_id: Entity UUID
            length: Summary length

        Returns:
            Summary response
        """
        # Get content based on level
        content, title, source_chunks = await self._get_content(level, entity_id)

        if not content:
            return {
                "entity_id": entity_id,
                "level": level,
                "title": "Unknown",
                "summary": "Không tìm thấy nội dung.",
                "length": length,
                "word_count": 0,
                "source_chunks": 0,
            }

        # Generate summary
        word_count = LENGTH_WORDS.get(length, 300)
        summary = await self._summarize(content, word_count)

        return {
            "entity_id": entity_id,
            "level": level,
            "title": title,
            "summary": summary,
            "length": length,
            "word_count": len(summary.split()),
            "source_chunks": source_chunks,
        }

    async def _get_content(
        self,
        level: SearchLevel,
        entity_id: UUID,
    ) -> tuple:
        """Get content, title, and chunk count for an entity."""
        content = ""
        title = ""
        chunk_count = 0

        if level == SearchLevel.SERIES:
            series = await self.series_repo.get_with_grades(entity_id)
            if series:
                title = series.name
                content = series.description or ""
                # Get summaries from all books in series
                for grade in series.grades:
                    grade_with_books = await self.grade_repo.get_with_books(grade.id)
                    if grade_with_books:
                        for book in grade_with_books.books:
                            if book.summary:
                                content += f"\n\n{book.title}: {book.summary}"
                            chunk_count += 1

        elif level == SearchLevel.GRADE:
            grade = await self.grade_repo.get_with_books(entity_id)
            if grade:
                title = grade.name
                # Get summaries from all books
                for book in grade.books:
                    if book.summary:
                        content += f"\n\n{book.title}: {book.summary}"
                    chunk_count += 1

        elif level == SearchLevel.BOOK:
            book = await self.book_repo.get_with_chapters(entity_id)
            if book:
                title = book.title or f"Sách {book.book_type}"
                # Get all chapter content
                for chapter in book.chapters:
                    chapter_with_sections = await self.chapter_repo.get_with_sections(chapter.id)
                    if chapter_with_sections:
                        for section in chapter_with_sections.sections:
                            chunks = await self.chunk_repo.get_active_by_section(section.id)
                            for chunk in chunks:
                                content += f"\n\n{chunk.content}"
                                chunk_count += 1

        elif level == SearchLevel.CHAPTER:
            chapter = await self.chapter_repo.get_with_sections(entity_id)
            if chapter:
                title = chapter.title or f"Chương {chapter.chapter_number}"
                for section in chapter.sections:
                    chunks = await self.chunk_repo.get_active_by_section(section.id)
                    for chunk in chunks:
                        content += f"\n\n{chunk.content}"
                        chunk_count += 1

        elif level == SearchLevel.SECTION:
            section = await self.section_repo.get_with_chunks(entity_id)
            if section:
                title = section.title or f"Mục {section.section_number}"
                active_chunks = [c for c in section.chunks if c.is_active]
                for chunk in active_chunks:
                    content += f"\n\n{chunk.content}"
                    chunk_count += 1

        elif level == SearchLevel.CHUNK:
            chunk = await self.chunk_repo.get(entity_id)
            if chunk:
                title = f"Đoạn {chunk.chunk_index}"
                content = chunk.content
                chunk_count = 1

        return content.strip(), title, chunk_count

    async def _summarize(self, content: str, word_count: int) -> str:
        """Generate summary using LLM or extractive method."""
        client = self._get_llm_client()

        if client and len(content) > 500:
            try:
                # Use LLM for abstractive summary
                prompt = SUMMARY_PROMPT_TEMPLATE.format(
                    word_count=word_count,
                    content=content[:8000],  # Limit content length
                )

                response = await client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=word_count * 2,
                )

                return response.choices[0].message.content

            except Exception as e:
                logger.error(f"LLM summary failed: {e}")

        # Fallback: extractive summary (first N words)
        words = content.split()
        if len(words) <= word_count:
            return content

        # Take first sentences up to word count
        summary_words = []
        for word in words:
            summary_words.append(word)
            if len(summary_words) >= word_count:
                # Try to end at sentence boundary
                if word.endswith(('.', '!', '?', '。')):
                    break

        return " ".join(summary_words) + "..."

    async def batch_generate_summaries(
        self,
        level: SearchLevel,
        entity_ids: list,
        length: SummaryLength = SummaryLength.MEDIUM,
    ) -> list:
        """Generate summaries for multiple entities."""
        tasks = [
            self.generate_summary(level, entity_id, length)
            for entity_id in entity_ids
        ]
        return await asyncio.gather(*tasks)


async def get_summary_service(session: AsyncSession) -> SummaryService:
    """Factory function for summary service."""
    return SummaryService(session)
