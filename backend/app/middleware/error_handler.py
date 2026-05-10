"""Global exception → HTTP status + ApiResponse envelope mapping."""

from __future__ import annotations

import traceback

import structlog
from fastapi import Request
from fastapi.responses import JSONResponse

from app.errors import (
    AiUpstreamError,
    AppError,
    AuthError,
    BookNotReadyError,
    ConflictError,
    FileTooLargeError,
    ForbiddenError,
    IngestionError,
    InvalidPdfError,
    NoTocError,
    NotFoundError,
    ValidationError,
)
from app.models.api import ApiResponse

logger = structlog.get_logger(__name__)

_STATUS_MAP: dict[type, tuple[int, str]] = {
    AuthError: (401, "UNAUTHENTICATED"),
    ForbiddenError: (403, "FORBIDDEN"),
    NotFoundError: (404, "NOT_FOUND"),
    ConflictError: (409, "CONFLICT"),
    BookNotReadyError: (409, "BOOK_NOT_READY"),
    InvalidPdfError: (400, "INVALID_FILE"),
    NoTocError: (422, "NO_TOC"),
    ValidationError: (400, "VALIDATION_ERROR"),
    FileTooLargeError: (413, "FILE_TOO_LARGE"),
    AiUpstreamError: (502, "AI_UPSTREAM"),
    IngestionError: (500, "INGESTION_ERROR"),
}


def _make_error_response(status: int, code: str, message: str) -> JSONResponse:
    body = ApiResponse.fail(code=code, message=message)
    return JSONResponse(status_code=status, content=body.model_dump())


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    status, code = _STATUS_MAP.get(type(exc), (500, "INTERNAL_ERROR"))
    logger.warning(
        "handled_error",
        error_class=type(exc).__name__,
        message=exc.message,
        path=str(request.url.path),
    )
    return _make_error_response(status, code, exc.message)


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "unhandled_exception",
        path=str(request.url.path),
        traceback=traceback.format_exc(),
    )
    return _make_error_response(
        500,
        "INTERNAL_ERROR",
        "An internal server error occurred. Please try again later.",
    )
