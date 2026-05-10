"""Application exception hierarchy.

Every domain error must derive from AppError so the error handler middleware
can map it to the correct HTTP status code and API envelope.
"""

from __future__ import annotations


class AppError(Exception):
    """Base for all application-level errors."""

    default_message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


# ---- Auth ----

class AuthError(AppError):
    """401 — missing/invalid/expired JWT."""
    default_message = "Authentication required."


class ForbiddenError(AppError):
    """403 — authenticated but accessing another student's resource."""
    default_message = "You do not have access to this resource."


# ---- Resource ----

class NotFoundError(AppError):
    """404 — resource genuinely does not exist (not owned by someone else)."""
    default_message = "Resource not found."


class ConflictError(AppError):
    """409 — resource state prevents the requested action."""
    default_message = "Request conflicts with current resource state."


# ---- Validation ----

class InvalidPdfError(AppError):
    """400 — file is not a valid/readable PDF."""
    default_message = "The uploaded file is not a valid PDF."


class NoTocError(AppError):
    """422 — PDF has no machine-readable Table of Contents."""
    default_message = (
        "No machine-readable table of contents found; "
        "scanned PDFs are not supported in v1."
    )


class ValidationError(AppError):
    """400 — request body/param fails domain validation."""
    default_message = "Invalid request data."


class FileTooLargeError(AppError):
    """413 — upload exceeds MAX_UPLOAD_BYTES."""
    default_message = "Uploaded file exceeds the maximum allowed size."


# ---- AI / upstream ----

class AiUpstreamError(AppError):
    """502 — Anthropic returned 5xx or timed out after all retries."""
    default_message = (
        "The AI service is temporarily unavailable. Please retry in a moment."
    )


# ---- Ingestion ----

class IngestionError(AppError):
    """500 — unrecoverable ingestion pipeline failure."""
    default_message = "Book ingestion failed due to an internal error."


class BookNotReadyError(AppError):
    """409 — student tries to access a module while the book is still processing."""
    default_message = (
        "This book's modules are still being processed. Please check back shortly."
    )
