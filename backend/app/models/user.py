"""User domain model."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class User(BaseModel):
    """Represents a row in the `users` collection."""

    model_config = {"frozen": True}

    student_id: str  # UUIDv4; also the JWT `sub` claim
    email: str
    password_hash: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UserPublic(BaseModel):
    """Safe subset returned to callers (no password_hash)."""

    model_config = {"frozen": True}

    student_id: str
    email: str
    created_at: datetime
