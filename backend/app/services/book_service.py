"""Book management service."""

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.db.models import Book, ProcessingJob
from app.models.book import ProcessingStatus, ChunkingStrategy
from app.repositories import (
    BookRepository,
    ChapterRepository,
    SectionRepository,
    ChunkRepository,
    GradeRepository,
    SeriesRepository,
    JobRepository,
)
from app.services.cleanup import CleanupService
from app.services.pdf_processor import PDFProcessor

logger = get_logger(__name__)


class BookService:
    """Service for book management operations."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.book_repo = BookRepository(session)
        self.chapter_repo = ChapterRepository(session)
        self.section_repo = SectionRepository(session)
        self.chunk_repo = ChunkRepository(session)
        self.grade_repo = GradeRepository(session)
        self.series_repo = SeriesRepository(session)
        self.job_repo = JobRepository(session)
        self.cleanup_service = CleanupService(session)
        self.pdf_processor = PDFProcessor()

    async def upload_book(
        self,
        file: UploadFile,
        series_code: Optional[str] = None,
        grade: Optional[int] = None,
        book_type: Optional[str] = None,
        strategy: str = "hybrid",
    ) -> Dict[str, Any]:
        """
        Upload and process a PDF book.

        Args:
            file: Uploaded PDF file
            series_code: Series code (auto-detected if not provided)
            grade: Grade number (auto-detected if not provided)
            book_type: Book type (auto-detected if not provided)
            strategy: Chunking strategy

        Returns:
            Upload response with book and job IDs
        """
        # Save uploaded file
        file_id = str(uuid4())
        file_ext = Path(file.filename).suffix or ".pdf"
        file_path = Path(settings.UPLOAD_DIR) / f"{file_id}{file_ext}"

        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        file_size = os.path.getsize(file_path)

        # Parse filename if metadata not provided
        if not all([series_code, grade, book_type]):
            parsed = self.pdf_processor.parse_filename(file.filename)
            series_code = series_code or parsed.get("series_code", "HTLT")
            grade = grade or parsed.get("grade", 1)
            book_type = book_type or parsed.get("book_type", "general")

        # Get or create grade
        series = await self.series_repo.get_by_code(series_code)
        if not series:
            return {
                "error": f"Series '{series_code}' not found",
                "status": ProcessingStatus.FAILED,
            }

        grade_obj = await self.grade_repo.get_by_series_and_number(series.id, grade)
        if not grade_obj:
            return {
                "error": f"Grade {grade} not found in series {series_code}",
                "status": ProcessingStatus.FAILED,
            }

        # Check for existing book
        existing = await self.book_repo.get_by_grade_and_type(grade_obj.id, book_type)
        if existing:
            # Delete old book and replace
            await self.cleanup_service.delete_book_cascade(existing.id)

        # Create book record
        book = await self.book_repo.create({
            "grade_id": grade_obj.id,
            "book_type": book_type,
            "title": file.filename.replace(file_ext, ""),
            "file_path": str(file_path),
            "file_size": file_size,
            "processing_status": ProcessingStatus.PENDING.value,
        })

        # Create processing job
        job = await self.job_repo.create({
            "book_id": book.id,
            "job_type": "process",
            "status": ProcessingStatus.PENDING.value,
            "config": {
                "strategy": strategy,
                "file_path": str(file_path),
            },
        })

        await self.session.commit()

        # Trigger background processing (would use Celery in production)
        # For now, just return the job info
        logger.info(f"Book uploaded: {book.id}, job: {job.id}")

        return {
            "book_id": book.id,
            "job_id": job.id,
            "message": f"Book uploaded successfully. Processing with '{strategy}' strategy.",
            "status": ProcessingStatus.PENDING,
        }

    async def upload_books_batch(
        self,
        files: List[UploadFile],
        strategy: str = "hybrid",
    ) -> List[Dict[str, Any]]:
        """Upload multiple books."""
        results = []

        for file in files:
            result = await self.upload_book(file, strategy=strategy)
            results.append(result)

        return results

    async def list_books(
        self,
        series_id: Optional[UUID] = None,
        grade_id: Optional[UUID] = None,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """List books with filters."""
        books = []

        if grade_id:
            books = await self.book_repo.get_by_grade(grade_id)
        elif series_id:
            # Get all grades in series
            grades = await self.grade_repo.get_by_series(series_id)
            for grade in grades:
                grade_books = await self.book_repo.get_by_grade(grade.id)
                books.extend(grade_books)
        else:
            books = await self.book_repo.get_all(skip=skip, limit=limit)

        if status:
            books = [b for b in books if b.processing_status == status]

        return {
            "items": books[skip:skip + limit],
            "total": len(books),
            "skip": skip,
            "limit": limit,
        }

    async def get_book(self, book_id: UUID) -> Optional[Dict[str, Any]]:
        """Get book details with stats."""
        book = await self.book_repo.get_with_chapters(book_id)
        if not book:
            return None

        # Get grade and series info
        grade = await self.grade_repo.get(book.grade_id)
        series = await self.series_repo.get(grade.series_id) if grade else None

        # Count stats
        sections_count = 0
        chunks_count = 0

        for chapter in book.chapters:
            sections = await self.section_repo.get_by_chapter(chapter.id)
            sections_count += len(sections)

            for section in sections:
                chunks = await self.chunk_repo.get_active_by_section(section.id)
                chunks_count += len(chunks)

        return {
            "id": book.id,
            "grade_id": book.grade_id,
            "title": book.title,
            "author": book.author,
            "book_type": book.book_type,
            "total_pages": book.total_pages,
            "file_path": book.file_path,
            "processing_status": book.processing_status,
            "created_at": book.created_at,
            "series_id": series.id if series else None,
            "series_code": series.code if series else None,
            "grade_number": grade.grade_number if grade else None,
            "chapters_count": len(book.chapters),
            "sections_count": sections_count,
            "chunks_count": chunks_count,
            "summary": book.summary,
            "processed_at": book.processed_at,
        }

    async def delete_book(self, book_id: UUID) -> Dict[str, Any]:
        """Delete a book and all associated data."""
        stats = await self.cleanup_service.delete_book_cascade(book_id)
        return {
            "message": "Book deleted successfully",
            "deleted": stats,
        }

    async def reprocess_book(
        self,
        book_id: UUID,
        strategy: str = "hybrid",
        chunk_size_min: int = 300,
        chunk_size_max: int = 800,
        overlap: int = 100,
    ) -> Dict[str, Any]:
        """Reprocess a book with new settings."""
        book = await self.book_repo.get(book_id)
        if not book:
            return {"error": "Book not found"}

        # Create new processing job
        job = await self.job_repo.create({
            "book_id": book.id,
            "job_type": "reprocess",
            "status": ProcessingStatus.PENDING.value,
            "config": {
                "strategy": strategy,
                "chunk_size_min": chunk_size_min,
                "chunk_size_max": chunk_size_max,
                "overlap": overlap,
            },
        })

        # Update book status
        await self.book_repo.update(book_id, {
            "processing_status": ProcessingStatus.PENDING.value,
        })

        await self.session.commit()

        return {
            "book_id": book_id,
            "job_id": job.id,
            "message": f"Reprocessing started with '{strategy}' strategy.",
            "status": ProcessingStatus.PENDING,
        }


async def get_book_service(session: AsyncSession) -> BookService:
    """Factory function for book service."""
    return BookService(session)
