"""Processing job status endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.job import JobDetail, JobResponse, JobStatus
from app.repositories import JobRepository

router = APIRouter()


@router.get("", response_model=List[JobResponse])
async def list_jobs(
    status: Optional[JobStatus] = Query(None),
    book_id: Optional[UUID] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> List[JobResponse]:
    """
    List processing jobs with optional filters.

    - **status**: Filter by job status (pending, processing, completed, failed)
    - **book_id**: Filter by book
    """
    job_repo = JobRepository(db)

    if book_id:
        jobs = await job_repo.get_by_book(book_id)
    elif status:
        jobs = await job_repo.get_by_status(status.value)
    else:
        jobs = await job_repo.get_all(skip=skip, limit=limit, order_by="created_at")

    # Apply filters
    if status and not book_id:
        jobs = [j for j in jobs if j.status == status.value]

    return [
        JobResponse(
            id=j.id,
            book_id=j.book_id,
            job_type=j.job_type,
            status=JobStatus(j.status),
            progress=j.progress or 0,
            created_at=j.created_at,
            started_at=j.started_at,
            completed_at=j.completed_at,
        )
        for j in jobs[skip:skip + limit]
    ]


@router.get("/{job_id}", response_model=JobDetail)
async def get_job(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> JobDetail:
    """
    Get job details with progress information.

    Returns current progress percentage and any error messages.
    """
    job_repo = JobRepository(db)
    job = await job_repo.get(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobDetail(
        id=job.id,
        book_id=job.book_id,
        job_type=job.job_type,
        status=JobStatus(job.status),
        progress=job.progress or 0,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        current_step=job.current_step,
        error_message=job.error_message,
        config=job.config,
        result=job.result,
    )


@router.post("/{job_id}/cancel")
async def cancel_job(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Cancel a pending or processing job."""
    job_repo = JobRepository(db)
    job = await job_repo.get(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status not in ["pending", "processing"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel job with status '{job.status}'"
        )

    await job_repo.cancel_job(job_id)
    await db.commit()

    return {"message": "Job cancelled successfully", "job_id": str(job_id)}


@router.get("/stats/overview")
async def get_jobs_stats(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get overview statistics for processing jobs."""
    job_repo = JobRepository(db)

    pending = await job_repo.get_pending_jobs(limit=100)
    running = await job_repo.get_running_jobs()

    return {
        "pending_count": len(pending),
        "running_count": len(running),
        "running_jobs": [
            {
                "id": str(j.id),
                "book_id": str(j.book_id),
                "progress": j.progress or 0,
                "current_step": j.current_step,
            }
            for j in running
        ],
    }
