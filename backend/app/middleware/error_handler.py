"""Error handling middleware."""

import time
import traceback
import uuid
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppException(Exception):
    """Base application exception."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: str = "INTERNAL_ERROR",
        details: dict = None,
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)


class NotFoundError(AppException):
    """Resource not found error."""

    def __init__(self, resource: str, resource_id: str = None):
        message = f"{resource} not found"
        if resource_id:
            message = f"{resource} with id '{resource_id}' not found"
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND",
            details={"resource": resource, "resource_id": resource_id},
        )


class ValidationError(AppException):
    """Validation error."""

    def __init__(self, message: str, details: dict = None):
        super().__init__(
            message=message,
            status_code=422,
            error_code="VALIDATION_ERROR",
            details=details or {},
        )


class ConflictError(AppException):
    """Resource conflict error."""

    def __init__(self, message: str, details: dict = None):
        super().__init__(
            message=message,
            status_code=409,
            error_code="CONFLICT",
            details=details or {},
        )


class ServiceUnavailableError(AppException):
    """Service unavailable error."""

    def __init__(self, service: str, message: str = None):
        super().__init__(
            message=message or f"Service '{service}' is unavailable",
            status_code=503,
            error_code="SERVICE_UNAVAILABLE",
            details={"service": service},
        )


async def error_handler_middleware(request: Request, call_next: Callable) -> Response:
    """Middleware for handling errors and logging requests."""
    request_id = str(uuid.uuid4())
    start_time = time.time()

    # Add request ID to request state
    request.state.request_id = request_id

    try:
        response = await call_next(request)

        # Log successful request
        process_time = time.time() - start_time
        logger.info(
            "request_completed",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            process_time_ms=round(process_time * 1000, 2),
        )

        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        return response

    except AppException as e:
        # Handle application exceptions
        process_time = time.time() - start_time
        logger.warning(
            "request_error",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=e.status_code,
            error_code=e.error_code,
            message=e.message,
            process_time_ms=round(process_time * 1000, 2),
        )
        return JSONResponse(
            status_code=e.status_code,
            content={
                "error": {
                    "code": e.error_code,
                    "message": e.message,
                    "details": e.details,
                    "request_id": request_id,
                }
            },
            headers={"X-Request-ID": request_id},
        )

    except Exception as e:
        # Handle unexpected exceptions
        process_time = time.time() - start_time
        logger.error(
            "request_failed",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            error=str(e),
            traceback=traceback.format_exc(),
            process_time_ms=round(process_time * 1000, 2),
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "request_id": request_id,
                }
            },
            headers={"X-Request-ID": request_id},
        )
