"""Processing job repository."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.job import ProcessingJob
from app.repositories.base import BaseRepository


class JobRepository(BaseRepository[ProcessingJob]):
    """Repository for ProcessingJob model."""

    def __init__(self, session: AsyncSession):
        super().__init__(ProcessingJob, session)

    async def get_by_book(self, book_id: UUID) -> List[ProcessingJob]:
        """Get all jobs for a book."""
        result = await self.session.execute(
            select(ProcessingJob)
            .where(ProcessingJob.book_id == book_id)
            .order_by(ProcessingJob.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_latest_by_book(self, book_id: UUID) -> Optional[ProcessingJob]:
        """Get the latest job for a book."""
        result = await self.session.execute(
            select(ProcessingJob)
            .where(ProcessingJob.book_id == book_id)
            .order_by(ProcessingJob.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_by_status(self, status: str) -> List[ProcessingJob]:
        """Get jobs by status."""
        result = await self.session.execute(
            select(ProcessingJob)
            .where(ProcessingJob.status == status)
            .order_by(ProcessingJob.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_pending_jobs(self, limit: int = 10) -> List[ProcessingJob]:
        """Get pending jobs ordered by creation time."""
        result = await self.session.execute(
            select(ProcessingJob)
            .where(ProcessingJob.status == "pending")
            .order_by(ProcessingJob.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_running_jobs(self) -> List[ProcessingJob]:
        """Get currently running jobs."""
        result = await self.session.execute(
            select(ProcessingJob)
            .where(ProcessingJob.status == "processing")
            .order_by(ProcessingJob.started_at)
        )
        return list(result.scalars().all())

    async def start_job(self, id: UUID) -> Optional[ProcessingJob]:
        """Mark a job as started."""
        return await self.update(id, {
            "status": "processing",
            "started_at": datetime.utcnow(),
        })

    async def complete_job(
        self,
        id: UUID,
        result: Optional[dict] = None,
    ) -> Optional[ProcessingJob]:
        """Mark a job as completed."""
        data = {
            "status": "completed",
            "completed_at": datetime.utcnow(),
        }
        if result:
            data["result"] = result
        return await self.update(id, data)

    async def fail_job(
        self,
        id: UUID,
        error_message: str,
    ) -> Optional[ProcessingJob]:
        """Mark a job as failed."""
        return await self.update(id, {
            "status": "failed",
            "completed_at": datetime.utcnow(),
            "error_message": error_message,
        })

    async def update_progress(
        self,
        id: UUID,
        progress: int,
        current_step: Optional[str] = None,
    ) -> Optional[ProcessingJob]:
        """Update job progress."""
        data = {"progress": progress}
        if current_step:
            data["current_step"] = current_step
        return await self.update(id, data)

    async def cancel_job(self, id: UUID) -> Optional[ProcessingJob]:
        """Cancel a job."""
        return await self.update(id, {
            "status": "cancelled",
            "completed_at": datetime.utcnow(),
        })

    async def get_jobs_by_type(
        self,
        job_type: str,
        status: Optional[str] = None,
    ) -> List[ProcessingJob]:
        """Get jobs by type."""
        stmt = select(ProcessingJob).where(ProcessingJob.job_type == job_type)

        if status:
            stmt = stmt.where(ProcessingJob.status == status)

        result = await self.session.execute(
            stmt.order_by(ProcessingJob.created_at.desc())
        )
        return list(result.scalars().all())

    async def cleanup_stale_jobs(self, hours: int = 24) -> int:
        """Mark stale processing jobs as failed."""
        from datetime import timedelta

        cutoff = datetime.utcnow() - timedelta(hours=hours)

        result = await self.session.execute(
            update(ProcessingJob)
            .where(ProcessingJob.status == "processing")
            .where(ProcessingJob.started_at < cutoff)
            .values(
                status="failed",
                error_message="Job timed out",
                completed_at=datetime.utcnow(),
            )
        )
        await self.session.flush()
        return result.rowcount
