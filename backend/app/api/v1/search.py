"""Search and summary endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.search import (
    SearchLevel,
    SearchResponse,
    SummaryLength,
    SummaryResponse,
)
from app.services.search_service import get_search_service
from app.services.summary_service import get_summary_service
from app.services.rechunk_service import get_rechunk_service

router = APIRouter()


@router.get("", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=2, description="Search query"),
    level: Optional[SearchLevel] = Query(None, description="Search level"),
    series_id: Optional[UUID] = Query(None),
    grade_id: Optional[UUID] = Query(None),
    book_id: Optional[UUID] = Query(None),
    chapter_id: Optional[UUID] = Query(None),
    strategy: Optional[str] = Query(None, description="Filter by chunking strategy"),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """
    Semantic search across the book collection.

    - **q**: Search query in Vietnamese
    - **level**: Search level (series, grade, book, chapter, section, chunk)
    - **series_id/grade_id/book_id/chapter_id**: Filter by hierarchy
    - **strategy**: Filter by chunking strategy used
    - **limit**: Maximum number of results
    """
    search_service = await get_search_service(db)

    result = await search_service.search(
        query=q,
        level=level,
        series_id=series_id,
        grade_id=grade_id,
        book_id=book_id,
        chapter_id=chapter_id,
        strategy=strategy,
        limit=limit,
    )

    return SearchResponse(**result)


@router.get("/summary/{level}/{entity_id}", response_model=SummaryResponse)
async def get_summary(
    level: SearchLevel,
    entity_id: UUID,
    length: SummaryLength = Query(SummaryLength.MEDIUM),
    db: AsyncSession = Depends(get_db),
) -> SummaryResponse:
    """
    Get summary for any hierarchy level.

    - **level**: Hierarchy level (series, grade, book, chapter, section)
    - **entity_id**: ID of the entity to summarize
    - **length**: Summary length (short ~100 words, medium ~300 words, long ~500 words)
    """
    summary_service = await get_summary_service(db)

    result = await summary_service.generate_summary(
        level=level,
        entity_id=entity_id,
        length=length,
    )

    return SummaryResponse(**result)


@router.post("/rechunk")
async def rechunk(
    scope: str = Query(..., description="Scope: section, chapter, book"),
    target_id: UUID = Query(..., description="ID of the target entity"),
    new_strategy: str = Query(..., description="New chunking strategy"),
    keep_old_versions: bool = Query(True),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Re-chunk content with a different strategy.

    - **scope**: Re-chunking scope (section, chapter, book)
    - **target_id**: ID of the entity to re-chunk
    - **new_strategy**: New chunking strategy (hybrid, semantic, agentic, recursive)
    - **keep_old_versions**: Keep old chunk versions for rollback
    """
    # Validate strategy
    valid_strategies = ["hybrid", "semantic", "agentic", "recursive"]
    if new_strategy not in valid_strategies:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid strategy. Must be one of: {valid_strategies}"
        )

    rechunk_service = await get_rechunk_service(db)

    if scope == "section":
        result = await rechunk_service.rechunk_section(
            section_id=target_id,
            new_strategy=new_strategy,
            keep_old_versions=keep_old_versions,
        )
    elif scope == "chapter":
        result = await rechunk_service.rechunk_chapter(
            chapter_id=target_id,
            new_strategy=new_strategy,
            keep_old_versions=keep_old_versions,
        )
    elif scope == "book":
        result = await rechunk_service.rechunk_book(
            book_id=target_id,
            new_strategy=new_strategy,
            keep_old_versions=keep_old_versions,
        )
    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid scope. Must be one of: section, chapter, book"
        )

    return result


@router.post("/rollback/{section_id}")
async def rollback_chunks(
    section_id: UUID,
    target_version: Optional[int] = Query(None, description="Target version"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Rollback section chunks to a previous version.

    - **section_id**: Section UUID
    - **target_version**: Target version (None = previous version)
    """
    rechunk_service = await get_rechunk_service(db)

    result = await rechunk_service.rollback_section(
        section_id=section_id,
        target_version=target_version,
    )

    return result


@router.get("/versions/{section_id}/{chunk_index}")
async def get_chunk_versions(
    section_id: UUID,
    chunk_index: int,
    db: AsyncSession = Depends(get_db),
) -> list:
    """
    Get all versions of a specific chunk.

    - **section_id**: Section UUID
    - **chunk_index**: Chunk index within section
    """
    rechunk_service = await get_rechunk_service(db)

    return await rechunk_service.get_chunk_versions(
        section_id=section_id,
        chunk_index=chunk_index,
    )


@router.get("/compare-strategies/{section_id}")
async def compare_strategies(
    section_id: UUID,
    strategies: str = Query("hybrid,semantic,recursive", description="Comma-separated strategies"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Compare different chunking strategies on a section.

    - **section_id**: Section UUID
    - **strategies**: Comma-separated list of strategies to compare
    """
    strategy_list = [s.strip() for s in strategies.split(",")]

    rechunk_service = await get_rechunk_service(db)

    return await rechunk_service.compare_strategies(
        section_id=section_id,
        strategies=strategy_list,
    )
