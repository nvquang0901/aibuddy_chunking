"""Pydantic schemas for search and summary."""

from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SearchLevel(str, Enum):
    """Search hierarchy level."""

    SERIES = "series"
    GRADE = "grade"
    BOOK = "book"
    CHAPTER = "chapter"
    SECTION = "section"
    CHUNK = "chunk"


class SummaryLength(str, Enum):
    """Summary length options."""

    SHORT = "short"  # ~100 words
    MEDIUM = "medium"  # ~300 words
    LONG = "long"  # ~500 words


class SearchRequest(BaseModel):
    """Search request schema."""

    query: str = Field(..., min_length=2)
    level: Optional[SearchLevel] = None
    series_id: Optional[UUID] = None
    grade_id: Optional[UUID] = None
    book_id: Optional[UUID] = None
    chapter_id: Optional[UUID] = None
    strategy: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=50)


class SearchResult(BaseModel):
    """Single search result."""

    id: UUID
    level: SearchLevel
    content: str
    score: float
    # Hierarchy path
    series_code: Optional[str] = None
    grade_number: Optional[int] = None
    book_title: Optional[str] = None
    chapter_title: Optional[str] = None
    section_title: Optional[str] = None
    # Additional metadata
    page_number: Optional[int] = None
    semantic_topic: Optional[str] = None


class SearchResponse(BaseModel):
    """Search response with results."""

    query: str
    level: Optional[SearchLevel]
    results: List[SearchResult]
    total: int
    search_time_ms: float


class SummaryResponse(BaseModel):
    """Summary response."""

    entity_id: UUID
    level: SearchLevel
    title: str
    summary: str
    length: SummaryLength
    word_count: int
    source_chunks: int  # Number of chunks used for summary
