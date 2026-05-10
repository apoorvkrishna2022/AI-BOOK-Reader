"""Module domain model — the core learning unit."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.notes import Notes


class ConversationTurn(BaseModel):
    """A single message in a module's conversation history."""

    model_config = {"frozen": True}

    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    is_synthetic_opening: bool = False  # True for proactive first AI message (US-04)
    is_recap: bool = False             # True for returning-student recap (US-05)


class Module(BaseModel):
    """Represents a document in the `modules` collection.

    All 11 spec fields plus additional fields from PRD decisions.
    """

    model_config = {"frozen": True}

    module_id: str                         # e.g., "book_<id>_ch1_m2"
    book_id: str
    student_id: str                        # denormalised for O(1) auth filter
    title: str
    sequence: int                          # 1-indexed within chapter
    chapter: str                           # parent chapter title
    chapter_index: int                     # 1-indexed within book
    page_start: int
    page_end: int
    source_text: str
    summary: str = ""
    prerequisites: list[str] = Field(default_factory=list)
    key_concepts: list[str] = Field(default_factory=list)
    estimated_read_time: int = 1           # minutes
    has_non_text_content: bool = False
    ingestion_warnings: list[str] = Field(default_factory=list)
    conversation_history: list[ConversationTurn] = Field(default_factory=list)
    current_page: int | None = None             # page the tutor is currently teaching
    notes: Notes | None = None
    notes_generation_status: Literal["idle", "in_progress", "completed", "failed"] = "idle"
    notes_generation_started_at: datetime | None = None
    last_message_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ModuleSummary(BaseModel):
    """Lightweight view used in the module tree (GET /books/{id}/modules)."""

    model_config = {"frozen": True}

    module_id: str
    title: str
    sequence: int
    chapter: str
    estimated_read_time: int
    has_non_text_content: bool
