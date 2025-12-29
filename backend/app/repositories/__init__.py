"""PostgreSQL repository layer for CRUD operations."""

from app.repositories.base import BaseRepository
from app.repositories.book import BookRepository
from app.repositories.chapter import ChapterRepository
from app.repositories.chunk import ChunkRepository
from app.repositories.entity import EntityRepository
from app.repositories.grade import GradeRepository
from app.repositories.job import JobRepository
from app.repositories.section import SectionRepository
from app.repositories.series import SeriesRepository

__all__ = [
    "BaseRepository",
    "SeriesRepository",
    "GradeRepository",
    "BookRepository",
    "ChapterRepository",
    "SectionRepository",
    "ChunkRepository",
    "EntityRepository",
    "JobRepository",
]
