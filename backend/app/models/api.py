"""Generic API response envelope and request models."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    """Machine-readable error payload."""

    code: str
    message: str
    details: Any | None = None


class ApiResponse(BaseModel, Generic[T]):
    """Standard response envelope for all endpoints.

    Success: { success: true, data: <T>, error: null }
    Error:   { success: false, data: null, error: { code, message, details } }
    """

    success: bool
    data: T | None = None
    error: ErrorDetail | None = None

    @classmethod
    def ok(cls, data: T) -> "ApiResponse[T]":
        return cls(success=True, data=data, error=None)

    @classmethod
    def fail(cls, code: str, message: str, details: Any | None = None) -> "ApiResponse[None]":
        return cls(
            success=False,
            data=None,
            error=ErrorDetail(code=code, message=message, details=details),
        )


# ---- Auth request models ----

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=8)


class LoginRequest(BaseModel):
    email: str
    password: str


# ---- Message request model ----

class SendMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


# ---- Notes edit request model ----

class UpdateNotesRequest(BaseModel):
    summary: str | None = Field(default=None, max_length=2000)
    annotations: list[str] = Field(default_factory=list, max_length=50)
