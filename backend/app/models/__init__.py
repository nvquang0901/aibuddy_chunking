"""Pydantic schemas for API request/response."""

from app.models.book import (
    BookCreate,
    BookDetail,
    BookList,
    BookProcessRequest,
    BookResponse,
    BookType,
    ChunkingStrategy,
    ProcessingStatus,
    UploadResponse,
)
from app.models.chat import (
    ChatRequest,
    ChatResponse,
    Citation,
    LLMProvider,
    StreamToken,
)
from app.models.hierarchy import (
    ChapterDetail,
    ChapterResponse,
    ChunkDetail,
    ChunkResponse,
    EntityResponse,
    GradeDetail,
    GradeResponse,
    SectionDetail,
    SectionResponse,
    SeriesDetail,
    SeriesResponse,
)
from app.models.job import JobDetail, JobResponse, JobStatus, JobType
from app.models.search import (
    SearchLevel,
    SearchRequest,
    SearchResponse,
    SearchResult,
    SummaryLength,
    SummaryResponse,
)

__all__ = [
    # Book
    "BookCreate",
    "BookDetail",
    "BookList",
    "BookProcessRequest",
    "BookResponse",
    "BookType",
    "ChunkingStrategy",
    "ProcessingStatus",
    "UploadResponse",
    # Chat
    "ChatRequest",
    "ChatResponse",
    "Citation",
    "LLMProvider",
    "StreamToken",
    # Hierarchy
    "ChapterDetail",
    "ChapterResponse",
    "ChunkDetail",
    "ChunkResponse",
    "EntityResponse",
    "GradeDetail",
    "GradeResponse",
    "SectionDetail",
    "SectionResponse",
    "SeriesDetail",
    "SeriesResponse",
    # Job
    "JobDetail",
    "JobResponse",
    "JobStatus",
    "JobType",
    # Search
    "SearchLevel",
    "SearchRequest",
    "SearchResponse",
    "SearchResult",
    "SummaryLength",
    "SummaryResponse",
]
