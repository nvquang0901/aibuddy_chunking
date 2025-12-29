"""LangExtract service for intelligent structure extraction."""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ExtractedChapter:
    """Extracted chapter information."""

    number: int
    title: str
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    content: str = ""
    sections: List["ExtractedSection"] = field(default_factory=list)


@dataclass
class ExtractedSection:
    """Extracted section information."""

    number: int
    title: str
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    content: str = ""


@dataclass
class ExtractedEntity:
    """Extracted entity/concept."""

    name: str
    entity_type: str  # concept, term, person, formula
    description: Optional[str] = None
    source_text: Optional[str] = None
    source_position: Optional[int] = None


@dataclass
class BookStructure:
    """Extracted book structure."""

    title: Optional[str] = None
    author: Optional[str] = None
    chapters: List[ExtractedChapter] = field(default_factory=list)
    entities: List[ExtractedEntity] = field(default_factory=list)
    summary: Optional[str] = None


class StructureExtractor:
    """Extract book structure using pattern matching and LLM."""

    def __init__(self):
        self.llm_client = None
        self.use_llm = False

    def _init_llm(self):
        """Initialize LLM client for advanced extraction."""
        if settings.GOOGLE_API_KEY:
            try:
                import google.generativeai as genai

                genai.configure(api_key=settings.GOOGLE_API_KEY)
                self.llm_client = genai.GenerativeModel("gemini-1.5-flash")
                self.use_llm = True
                logger.info("Gemini LLM initialized for extraction")
            except Exception as e:
                logger.warning(f"Failed to initialize Gemini: {e}")

    def extract_structure(self, text: str, metadata: Optional[Dict] = None) -> BookStructure:
        """
        Extract book structure from text.

        Args:
            text: Full text content of the book
            metadata: Optional metadata from PDF

        Returns:
            BookStructure with chapters, sections, entities
        """
        structure = BookStructure()

        # Extract title from metadata or text
        if metadata:
            structure.title = metadata.get("title")
            structure.author = metadata.get("author")

        # Extract chapters and sections using pattern matching
        structure.chapters = self._extract_chapters(text)

        # Extract entities
        structure.entities = self._extract_entities(text)

        # Generate summary if LLM available
        if self.use_llm:
            structure.summary = self._generate_summary(text[:10000])  # First 10k chars

        return structure

    def _extract_chapters(self, text: str) -> List[ExtractedChapter]:
        """Extract chapters from text using pattern matching."""
        chapters: List[ExtractedChapter] = []

        # Common Vietnamese chapter patterns
        chapter_patterns = [
            r"(?:CHƯƠNG|Chương|chương)\s+(\d+)[\s:.\-]+(.+?)(?=\n|$)",
            r"(?:BÀI|Bài|bài)\s+(\d+)[\s:.\-]+(.+?)(?=\n|$)",
            r"(?:PHẦN|Phần|phần)\s+(\d+)[\s:.\-]+(.+?)(?=\n|$)",
            r"Chapter\s+(\d+)[\s:.\-]+(.+?)(?=\n|$)",
        ]

        for pattern in chapter_patterns:
            matches = re.finditer(pattern, text, re.MULTILINE)
            for match in matches:
                chapter_num = int(match.group(1))
                chapter_title = match.group(2).strip()

                # Avoid duplicates
                if not any(c.number == chapter_num for c in chapters):
                    chapters.append(
                        ExtractedChapter(
                            number=chapter_num,
                            title=chapter_title,
                            content="",  # Will be filled later
                        )
                    )

        # Sort by chapter number
        chapters.sort(key=lambda c: c.number)

        # Extract sections for each chapter
        for i, chapter in enumerate(chapters):
            # Get chapter content (from current chapter to next chapter)
            start_pos = text.find(chapter.title)
            if i + 1 < len(chapters):
                end_pos = text.find(chapters[i + 1].title)
            else:
                end_pos = len(text)

            chapter_content = text[start_pos:end_pos] if start_pos >= 0 else ""
            chapter.content = chapter_content
            chapter.sections = self._extract_sections(chapter_content, chapter.number)

        return chapters

    def _extract_sections(self, chapter_text: str, chapter_num: int) -> List[ExtractedSection]:
        """Extract sections from chapter text."""
        sections: List[ExtractedSection] = []

        # Section patterns
        section_patterns = [
            rf"(?:{chapter_num}\.(\d+))[\s:.\-]+(.+?)(?=\n|$)",
            r"(?:MỤC|Mục|mục)\s+(\d+)[\s:.\-]+(.+?)(?=\n|$)",
            r"(\d+\.\d+)[\s:.\-]+(.+?)(?=\n|$)",
        ]

        for pattern in section_patterns:
            matches = re.finditer(pattern, chapter_text, re.MULTILINE)
            for match in matches:
                try:
                    section_num = int(match.group(1).split(".")[-1])
                except ValueError:
                    section_num = len(sections) + 1

                section_title = match.group(2).strip()

                if not any(s.number == section_num for s in sections):
                    sections.append(
                        ExtractedSection(
                            number=section_num,
                            title=section_title,
                        )
                    )

        sections.sort(key=lambda s: s.number)
        return sections

    def _extract_entities(self, text: str, max_entities: int = 100) -> List[ExtractedEntity]:
        """Extract key entities/concepts from text."""
        entities: List[ExtractedEntity] = []

        # Pattern for definitions
        definition_patterns = [
            r"([A-Z][a-zA-ZÀ-ỹ\s]+)\s+(?:là|được định nghĩa là|có nghĩa là)\s+(.+?)(?:\.|$)",
            r"(?:Định nghĩa|ĐỊNH NGHĨA)[\s:]+(.+?)\s+[:–-]\s+(.+?)(?:\.|$)",
        ]

        for pattern in definition_patterns:
            matches = re.finditer(pattern, text, re.MULTILINE)
            for match in matches:
                name = match.group(1).strip()
                description = match.group(2).strip()

                if len(name) > 2 and len(name) < 100:
                    entities.append(
                        ExtractedEntity(
                            name=name,
                            entity_type="concept",
                            description=description[:500] if description else None,
                            source_text=match.group(0)[:200],
                            source_position=match.start(),
                        )
                    )

                if len(entities) >= max_entities:
                    break

        return entities

    def _generate_summary(self, text: str, max_length: int = 300) -> Optional[str]:
        """Generate summary using LLM."""
        if not self.use_llm or not self.llm_client:
            return None

        try:
            prompt = f"""Tóm tắt ngắn gọn nội dung sau bằng tiếng Việt (tối đa {max_length} từ):

{text[:5000]}

Tóm tắt:"""

            response = self.llm_client.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            return None

    def generate_level_summary(
        self,
        content: str,
        level: str,
        title: str,
        length: str = "medium",
    ) -> str:
        """
        Generate summary for a hierarchy level.

        Args:
            content: Content to summarize
            level: Hierarchy level (series, grade, book, chapter, section)
            title: Title of the entity
            length: Summary length (short ~100 words, medium ~300 words, long ~500 words)

        Returns:
            Generated summary
        """
        word_counts = {"short": 100, "medium": 300, "long": 500}
        max_words = word_counts.get(length, 300)

        if not self.use_llm:
            # Fallback: Return first N words
            words = content.split()
            return " ".join(words[:max_words]) + "..."

        try:
            prompt = f"""Tạo bản tóm tắt cho {level} "{title}" bằng tiếng Việt.
Độ dài tối đa: {max_words} từ.

Nội dung:
{content[:8000]}

Tóm tắt:"""

            response = self.llm_client.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error(f"Level summary generation failed: {e}")
            words = content.split()
            return " ".join(words[:max_words]) + "..."


# Singleton instance
structure_extractor = StructureExtractor()
