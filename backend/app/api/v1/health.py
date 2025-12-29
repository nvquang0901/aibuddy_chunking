"""Health check endpoint."""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db

router = APIRouter()


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """
    Health check endpoint.

    Returns the status of all services:
    - database: PostgreSQL connection status
    - qdrant: Vector database connection status
    - disk: Available disk space
    """
    health_status = {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "services": {},
    }

    # Check PostgreSQL
    try:
        await db.execute(text("SELECT 1"))
        health_status["services"]["database"] = {
            "status": "healthy",
            "type": "postgresql",
        }
    except Exception as e:
        health_status["services"]["database"] = {
            "status": "unhealthy",
            "type": "postgresql",
            "error": str(e),
        }
        health_status["status"] = "degraded"

    # Check Qdrant
    try:
        from qdrant_client import QdrantClient

        client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
            api_key=settings.QDRANT_API_KEY,
            timeout=5,
        )
        collections = client.get_collections()
        health_status["services"]["qdrant"] = {
            "status": "healthy",
            "collections_count": len(collections.collections),
        }
    except Exception as e:
        health_status["services"]["qdrant"] = {
            "status": "unhealthy",
            "error": str(e),
        }
        health_status["status"] = "degraded"

    # Check disk space
    try:
        import shutil

        total, used, free = shutil.disk_usage("/")
        free_gb = free // (2**30)
        health_status["services"]["disk"] = {
            "status": "healthy" if free_gb > 1 else "warning",
            "free_gb": free_gb,
            "total_gb": total // (2**30),
        }
        if free_gb <= 1:
            health_status["status"] = "degraded"
    except Exception as e:
        health_status["services"]["disk"] = {
            "status": "unknown",
            "error": str(e),
        }

    return health_status


@router.get("/health/ready")
async def readiness_check() -> Dict[str, str]:
    """Kubernetes readiness probe."""
    return {"status": "ready"}


@router.get("/health/live")
async def liveness_check() -> Dict[str, str]:
    """Kubernetes liveness probe."""
    return {"status": "alive"}
