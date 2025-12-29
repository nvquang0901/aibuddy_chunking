"""Book management endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.book import (
    BookDetail,
    BookList,
    BookProcessRequest,
    BookResponse,
    ProcessingStatus,
    UploadResponse,
)
from app.services.book_service import get_book_service

router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_book(
    file: UploadFile = File(...),
    series_code: Optional[str] = Form(None),
    grade: Optional[int] = Form(None),
    book_type: Optional[str] = Form(None),
    strategy: str = Form("hybrid"),
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    """
    Upload a PDF book for processing.

    - **file**: PDF file (max 100MB)
    - **series_code**: Series code (HTLT, SĐ, TTNT, VHNT) - auto-detected if not provided
    - **grade**: Grade number (1-12) - auto-detected if not provided
    - **book_type**: Book type (LT, TH, general) - auto-detected if not provided
    - **strategy**: Chunking strategy (hybrid, semantic, agentic, recursive)
    """
    # Validate file
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    # Validate strategy
    valid_strategies = ["hybrid", "semantic", "agentic", "recursive"]
    if strategy not in valid_strategies:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid strategy. Must be one of: {valid_strategies}"
        )

    book_service = await get_book_service(db)

    result = await book_service.upload_book(
        file=file,
        series_code=series_code,
        grade=grade,
        book_type=book_type,
        strategy=strategy,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return UploadResponse(**result)


@router.post("/upload/batch", response_model=List[UploadResponse])
async def upload_books_batch(
    files: List[UploadFile] = File(...),
    strategy: str = Form("hybrid"),
    db: AsyncSession = Depends(get_db),
) -> List[UploadResponse]:
    """
    Upload multiple PDF books for batch processing.

    Series, grade, and book type are auto-detected from filenames.
    """
    # Validate files
    for file in files:
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail=f"Only PDF files are allowed: {file.filename}"
            )

    book_service = await get_book_service(db)

    results = await book_service.upload_books_batch(files=files, strategy=strategy)

    return [UploadResponse(**r) for r in results if "error" not in r]


@router.get("", response_model=BookList)
async def list_books(
    series_id: Optional[UUID] = Query(None),
    grade_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> BookList:
    """
    List all books with optional filters.

    - **series_id**: Filter by series
    - **grade_id**: Filter by grade
    - **status**: Filter by processing status (pending, processing, completed, failed)
    """
    book_service = await get_book_service(db)

    result = await book_service.list_books(
        series_id=series_id,
        grade_id=grade_id,
        status=status,
        skip=skip,
        limit=limit,
    )

    return BookList(**result)


@router.get("/{book_id}", response_model=BookDetail)
async def get_book(
    book_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> BookDetail:
    """Get book details including chapters count and processing info."""
    book_service = await get_book_service(db)

    result = await book_service.get_book(book_id)

    if not result:
        raise HTTPException(status_code=404, detail="Book not found")

    return BookDetail(**result)


@router.delete("/{book_id}")
async def delete_book(
    book_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Delete a book and all associated data.

    This will cascade delete:
    - All chapters, sections, and chunks
    - All embeddings in Qdrant
    - All extracted entities
    """
    book_service = await get_book_service(db)

    result = await book_service.delete_book(book_id)

    return result


@router.post("/{book_id}/reprocess", response_model=UploadResponse)
async def reprocess_book(
    book_id: UUID,
    request: BookProcessRequest,
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    """
    Reprocess a book with a different chunking strategy.

    This creates new chunk versions without deleting the old ones.
    """
    book_service = await get_book_service(db)

    result = await book_service.reprocess_book(
        book_id=book_id,
        strategy=request.strategy.value,
        chunk_size_min=request.chunk_size_min,
        chunk_size_max=request.chunk_size_max,
        overlap=request.overlap,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return UploadResponse(**result)
