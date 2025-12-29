"""PDF processing tasks."""

import asyncio
from datetime import datetime
from typing import Optional
from uuid import UUID

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.logging import get_logger
from app.db.models import Book, Chapter, Chunk, ProcessingJob, Section
from app.services.chunker.strategies import StrategyFactory
from app.services.extractor import structure_extractor
from app.services.pdf_processor import pdf_processor
from app.worker import celery_app

logger = get_logger(__name__)


def run_async(coro):
    """Run async function in sync context."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, name="app.tasks.processing.process_book")
def process_book(
    self,
    book_id: str,
    job_id: str,
    strategy: str = "hybrid",
) -> dict:
    """
    Process a book: extract text, structure, chunk, and embed.

    Args:
        book_id: Book UUID
        job_id: Processing job UUID
        strategy: Chunking strategy to use

    Returns:
        Processing result summary
    """
    logger.info(f"Starting book processing: book_id={book_id}, strategy={strategy}")

    async def _process():
        async with async_session_maker() as db:
            try:
                # Get book and job
                book = await db.get(Book, UUID(book_id))
                job = await db.get(ProcessingJob, UUID(job_id))

                if not book or not job:
                    raise ValueError("Book or job not found")

                # Update job status
                job.status = "processing"
                job.started_at = datetime.utcnow()
                await db.commit()

                # Step 1: Extract text from PDF (20%)
                logger.info(f"Extracting text from: {book.file_path}")
                extraction = pdf_processor.extract_all(book.file_path)

                job.progress = 20
                await db.commit()

                # Update book metadata
                book.total_pages = extraction.metadata.total_pages
                if extraction.metadata.title:
                    book.title = extraction.metadata.title
                if extraction.metadata.author:
                    book.author = extraction.metadata.author

                # Step 2: Extract structure (40%)
                logger.info("Extracting book structure")
                structure = structure_extractor.extract_structure(
                    extraction.full_text,
                    {"title": book.title, "author": book.author},
                )

                if structure.summary:
                    book.summary = structure.summary

                job.progress = 40
                await db.commit()

                # Step 3: Create chapters and sections (60%)
                logger.info(f"Creating {len(structure.chapters)} chapters")
                chapters_created = 0
                sections_created = 0
                chunks_created = 0

                # Get chunking strategy
                chunker = StrategyFactory.create(strategy)

                for ext_chapter in structure.chapters:
                    chapter = Chapter(
                        book_id=book.id,
                        chapter_number=ext_chapter.number,
                        title=ext_chapter.title,
                        summary=ext_chapter.content[:500] if ext_chapter.content else None,
                    )
                    db.add(chapter)
                    await db.flush()
                    chapters_created += 1

                    # Create sections
                    for ext_section in ext_chapter.sections:
                        section = Section(
                            chapter_id=chapter.id,
                            section_number=ext_section.number,
                            title=ext_section.title,
                            content=ext_section.content,
                        )
                        db.add(section)
                        await db.flush()
                        sections_created += 1

                        # Step 4: Create chunks (80%)
                        if ext_section.content or ext_chapter.content:
                            content = ext_section.content or ext_chapter.content
                            chunks_data = chunker.chunk(
                                content,
                                {
                                    "section_id": str(section.id),
                                    "chapter_id": str(chapter.id),
                                    "book_id": str(book.id),
                                },
                            )

                            for i, chunk_data in enumerate(chunks_data):
                                chunk = Chunk(
                                    section_id=section.id,
                                    chunk_index=i,
                                    content=chunk_data.content,
                                    token_count=chunk_data.token_count,
                                    semantic_topic=chunk_data.metadata.get("semantic_topic"),
                                    strategy_used=strategy,
                                    version=1,
                                    is_active=True,
                                    position_start=chunk_data.metadata.get("position_start"),
                                    position_end=chunk_data.metadata.get("position_end"),
                                )
                                db.add(chunk)
                                chunks_created += 1

                job.progress = 80
                await db.commit()

                # Step 5: Generate embeddings (100%)
                # TODO: Call embedding service
                logger.info("Generating embeddings...")
                job.progress = 100
                job.status = "completed"
                job.completed_at = datetime.utcnow()

                book.processing_status = "completed"
                book.processed_at = datetime.utcnow()

                await db.commit()

                result = {
                    "book_id": book_id,
                    "chapters": chapters_created,
                    "sections": sections_created,
                    "chunks": chunks_created,
                    "status": "completed",
                }

                logger.info(f"Book processing completed: {result}")
                return result

            except Exception as e:
                logger.error(f"Book processing failed: {e}")

                if job:
                    job.status = "failed"
                    job.error_message = str(e)
                    job.completed_at = datetime.utcnow()

                if book:
                    book.processing_status = "failed"

                await db.commit()
                raise

    return run_async(_process())


@celery_app.task(bind=True, name="app.tasks.processing.rechunk_content")
def rechunk_content(
    self,
    scope: str,
    target_id: str,
    new_strategy: str,
    keep_old_versions: bool = True,
) -> dict:
    """
    Re-chunk content with a new strategy.

    Args:
        scope: Scope (section, chapter, book, series)
        target_id: Target entity UUID
        new_strategy: New chunking strategy
        keep_old_versions: Whether to keep old versions

    Returns:
        Re-chunking result summary
    """
    logger.info(f"Re-chunking: scope={scope}, target_id={target_id}, strategy={new_strategy}")

    async def _rechunk():
        async with async_session_maker() as db:
            # TODO: Implement re-chunking logic
            # 1. Get target entity
            # 2. Deactivate old chunks (is_active = false)
            # 3. Create new chunks with version + 1
            # 4. Update embeddings in Qdrant
            pass

    return run_async(_rechunk())
