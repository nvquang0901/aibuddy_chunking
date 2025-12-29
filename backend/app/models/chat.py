"""Pydantic schemas for chat/RAG."""

from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class LLMProvider(str, Enum):
    """Available LLM providers."""

    OPENAI = "openai"
    GEMINI = "gemini"
    CLAUDE = "claude"
    OLLAMA = "ollama"


class Citation(BaseModel):
    """Citation from retrieved content."""

    chunk_id: UUID
    content: str
    score: float
    # Hierarchy path
    series_code: str
    grade_number: int
    book_title: Optional[str]
    chapter_title: Optional[str]
    section_title: Optional[str]
    page_number: Optional[int]


class ChatRequest(BaseModel):
    """Chat request schema."""

    question: str = Field(..., min_length=3)
    # Scope filters
    series_id: Optional[UUID] = None
    grade_id: Optional[UUID] = None
    book_id: Optional[UUID] = None
    # LLM settings
    provider: LLMProvider = LLMProvider.OPENAI
    model: Optional[str] = None  # If None, uses provider default
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=1024, ge=100, le=4096)
    # Retrieval settings
    top_k: int = Field(default=5, ge=1, le=20)
    expand_context: bool = True  # Expand to parent if needed


class ChatResponse(BaseModel):
    """Chat response schema."""

    question: str
    answer: str
    citations: List[Citation]
    provider: LLMProvider
    model: str
    # Metrics
    retrieval_time_ms: float
    generation_time_ms: float
    total_time_ms: float


class StreamToken(BaseModel):
    """Single streamed token."""

    token: str
    done: bool = False
    citations: Optional[List[Citation]] = None  # Only in final message
