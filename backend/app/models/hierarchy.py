"""Pydantic schemas for hierarchy entities."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel


# Series schemas
class SeriesBase(BaseModel):
    """Base series schema."""

    code: str
    name: str
    description: Optional[str] = None


class SeriesResponse(SeriesBase):
    """Series response schema."""

    id: UUID
    summary: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class SeriesDetail(SeriesResponse):
    """Detailed series response with counts."""

    grades_count: int
    books_count: int
    total_chunks: int


# Grade schemas
class GradeBase(BaseModel):
    """Base grade schema."""

    grade_number: int
    summary: Optional[str] = None


class GradeResponse(GradeBase):
    """Grade response schema."""

    id: UUID
    series_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class GradeDetail(GradeResponse):
    """Detailed grade response with counts."""

    series_code: str
    books_count: int
    total_chapters: int
    total_chunks: int


# Chapter schemas
class ChapterBase(BaseModel):
    """Base chapter schema."""

    chapter_number: int
    title: Optional[str] = None


class ChapterResponse(ChapterBase):
    """Chapter response schema."""

    id: UUID
    book_id: UUID
    start_page: Optional[int]
    end_page: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class ChapterDetail(ChapterResponse):
    """Detailed chapter response."""

    summary: Optional[str]
    sections_count: int
    chunks_count: int


# Section schemas
class SectionBase(BaseModel):
    """Base section schema."""

    section_number: int
    title: Optional[str] = None


class SectionResponse(SectionBase):
    """Section response schema."""

    id: UUID
    chapter_id: UUID
    start_page: Optional[int]
    end_page: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class SectionDetail(SectionResponse):
    """Detailed section response with content."""

    content: Optional[str]
    chunks_count: int


# Chunk schemas
class ChunkBase(BaseModel):
    """Base chunk schema."""

    chunk_index: int
    content: str


class ChunkResponse(ChunkBase):
    """Chunk response schema."""

    id: UUID
    section_id: UUID
    token_count: Optional[int]
    semantic_topic: Optional[str]
    strategy_used: str
    version: int
    is_active: bool
    position_start: Optional[int]
    position_end: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class ChunkDetail(ChunkResponse):
    """Detailed chunk response with hierarchy path."""

    series_code: str
    grade_number: int
    book_title: Optional[str]
    chapter_title: Optional[str]
    section_title: Optional[str]


# Entity schemas
class EntityBase(BaseModel):
    """Base entity schema."""

    name: str
    entity_type: Optional[str] = None
    description: Optional[str] = None


class EntityResponse(EntityBase):
    """Entity response schema."""

    id: UUID
    chunk_id: UUID
    source_text: Optional[str]
    source_position: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True
