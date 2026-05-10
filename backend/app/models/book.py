"""Book domain model."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Book(BaseModel):
    """Represents a document in the `books` collection."""

    model_config = {"frozen": True}

    book_id: str                          # UUIDv4, public id
    student_id: str
    title: str
    author: str | None = None
    raw_filename: str
    storage_path: str = ""
    status: Literal["pending", "processing", "ready", "failed"] = "pending"
    error_message: str | None = None
    ingestion_warnings: list[str] = Field(default_factory=list)
    module_count: int = 0
    upload_timestamp: datetime = Field(default_factory=datetime.utcnow)
    ingestion_started_at: datetime | None = None
    ingestion_completed_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
