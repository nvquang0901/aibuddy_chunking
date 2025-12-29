"""Hierarchy browsing endpoints for series, grades, chapters, sections."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.hierarchy import (
    ChapterDetail,
    ChapterResponse,
    ChunkResponse,
    EntityResponse,
    GradeDetail,
    GradeResponse,
    SectionDetail,
    SectionResponse,
    SeriesDetail,
    SeriesResponse,
)
from app.services.hierarchy_service import get_hierarchy_service

router = APIRouter()


# Series endpoints
@router.get("/series", response_model=List[SeriesResponse])
async def list_series(
    db: AsyncSession = Depends(get_db),
) -> List[SeriesResponse]:
    """List all series (HTLT, SĐ, TTNT, VHNT)."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.list_series()
    return [SeriesResponse(**r) for r in results]


@router.get("/series/{series_id}", response_model=SeriesDetail)
async def get_series(
    series_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> SeriesDetail:
    """Get series details with grades count."""
    hierarchy_service = await get_hierarchy_service(db)
    result = await hierarchy_service.get_series(series_id)

    if not result:
        raise HTTPException(status_code=404, detail="Series not found")

    return SeriesDetail(**result)


@router.get("/series/{series_id}/grades", response_model=List[GradeResponse])
async def list_series_grades(
    series_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> List[GradeResponse]:
    """List all grades in a series."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.list_series_grades(series_id)
    return [GradeResponse(**r) for r in results]


# Grade endpoints
@router.get("/grades/{grade_id}", response_model=GradeDetail)
async def get_grade(
    grade_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> GradeDetail:
    """Get grade details with books count."""
    hierarchy_service = await get_hierarchy_service(db)
    result = await hierarchy_service.get_grade(grade_id)

    if not result:
        raise HTTPException(status_code=404, detail="Grade not found")

    return GradeDetail(**result)


@router.get("/grades/{grade_id}/books")
async def list_grade_books(
    grade_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """List all books in a grade."""
    hierarchy_service = await get_hierarchy_service(db)
    return await hierarchy_service.list_grade_books(grade_id)


# Chapter endpoints
@router.get("/books/{book_id}/chapters", response_model=List[ChapterResponse])
async def list_book_chapters(
    book_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> List[ChapterResponse]:
    """List all chapters in a book."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.list_book_chapters(book_id)
    return [ChapterResponse(**r) for r in results]


@router.get("/chapters/{chapter_id}", response_model=ChapterDetail)
async def get_chapter(
    chapter_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ChapterDetail:
    """Get chapter details with sections."""
    hierarchy_service = await get_hierarchy_service(db)
    result = await hierarchy_service.get_chapter(chapter_id)

    if not result:
        raise HTTPException(status_code=404, detail="Chapter not found")

    return ChapterDetail(**result)


@router.get("/chapters/{chapter_id}/sections", response_model=List[SectionResponse])
async def list_chapter_sections(
    chapter_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> List[SectionResponse]:
    """List all sections in a chapter."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.list_chapter_sections(chapter_id)
    return [SectionResponse(**r) for r in results]


# Section endpoints
@router.get("/sections/{section_id}", response_model=SectionDetail)
async def get_section(
    section_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> SectionDetail:
    """Get section details with content."""
    hierarchy_service = await get_hierarchy_service(db)
    result = await hierarchy_service.get_section(section_id)

    if not result:
        raise HTTPException(status_code=404, detail="Section not found")

    return SectionDetail(**result)


@router.get("/sections/{section_id}/chunks", response_model=List[ChunkResponse])
async def list_section_chunks(
    section_id: UUID,
    version: Optional[int] = Query(None, description="Specific version, latest if not provided"),
    include_inactive: bool = Query(False, description="Include inactive (old) versions"),
    db: AsyncSession = Depends(get_db),
) -> List[ChunkResponse]:
    """List all chunks in a section."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.list_section_chunks(
        section_id=section_id,
        version=version,
        include_inactive=include_inactive,
    )
    return [ChunkResponse(**r) for r in results]


# Entity endpoints
@router.get("/entities", response_model=List[EntityResponse])
async def search_entities(
    name: str = Query(..., min_length=2),
    entity_type: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> List[EntityResponse]:
    """Search entities by name."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.search_entities(
        name=name,
        entity_type=entity_type,
        limit=limit,
    )
    return [EntityResponse(**r) for r in results]


@router.get("/chunks/{chunk_id}/entities", response_model=List[EntityResponse])
async def get_chunk_entities(
    chunk_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> List[EntityResponse]:
    """Get all entities extracted from a chunk."""
    hierarchy_service = await get_hierarchy_service(db)
    results = await hierarchy_service.get_chunk_entities(chunk_id)
    return [EntityResponse(**r) for r in results]
