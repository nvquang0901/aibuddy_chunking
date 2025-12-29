"""Pydantic schemas for book-related operations."""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ProcessingStatus(str, Enum):
    """Book processing status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ChunkingStrategy(str, Enum):
    """Available chunking strategies."""

    HYBRID = "hybrid"
    SEMANTIC = "semantic"
    AGENTIC = "agentic"
    RECURSIVE = "recursive"


class BookType(str, Enum):
    """Book type classification."""

    LT = "LT"  # Lý thuyết
    TH = "TH"  # Thực hành
    GENERAL = "general"


class BookBase(BaseModel):
    """Base book schema."""

    title: Optional[str] = None
    author: Optional[str] = None
    book_type: BookType = BookType.GENERAL


class BookCreate(BookBase):
    """Schema for creating a book."""

    file_path: str
    grade_id: UUID


class BookResponse(BaseModel):
    """Schema for book response."""

    id: UUID
    grade_id: UUID
    title: Optional[str]
    author: Optional[str]
    book_type: BookType
    total_pages: Optional[int]
    file_path: str
    processing_status: ProcessingStatus
    created_at: datetime

    class Config:
        from_attributes = True


class BookDetail(BookResponse):
    """Detailed book response with stats."""

    series_id: UUID
    series_code: str
    grade_number: int
    chapters_count: int
    sections_count: int
    chunks_count: int
    summary: Optional[str]
    processed_at: Optional[datetime]


class BookList(BaseModel):
    """Paginated book list response."""

    items: List[BookResponse]
    total: int
    skip: int
    limit: int


class BookProcessRequest(BaseModel):
    """Request schema for processing/reprocessing a book."""

    strategy: ChunkingStrategy = ChunkingStrategy.HYBRID
    chunk_size_min: int = Field(default=300, ge=100, le=500)
    chunk_size_max: int = Field(default=800, ge=500, le=2000)
    overlap: int = Field(default=100, ge=0, le=500)


class UploadResponse(BaseModel):
    """Response for book upload."""

    book_id: UUID
    job_id: UUID
    message: str
    status: ProcessingStatus
