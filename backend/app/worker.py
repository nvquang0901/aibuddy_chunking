"""Celery worker configuration and tasks."""

from celery import Celery

from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "book_chunking",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.processing"],
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    task_soft_time_limit=3000,  # 50 minutes soft limit
    worker_prefetch_multiplier=1,
    worker_concurrency=2,
)

# Task routing
celery_app.conf.task_routes = {
    "app.tasks.processing.*": {"queue": "processing"},
}
