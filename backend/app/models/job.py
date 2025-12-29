"""Pydantic schemas for processing jobs."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class JobStatus(str, Enum):
    """Job processing status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(str, Enum):
    """Job type."""

    EXTRACT = "extract"
    CHUNK = "chunk"
    EMBED = "embed"
    FULL = "full"  # All steps


class JobBase(BaseModel):
    """Base job schema."""

    job_type: JobType
    status: JobStatus = JobStatus.PENDING


class JobResponse(JobBase):
    """Job response schema."""

    id: UUID
    book_id: UUID
    progress: int
    created_at: datetime

    class Config:
        from_attributes = True


class JobDetail(JobResponse):
    """Detailed job response."""

    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    book_title: Optional[str]
    steps: list[dict] = []  # List of processing steps with status
