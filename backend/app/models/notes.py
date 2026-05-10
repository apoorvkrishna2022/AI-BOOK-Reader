"""Notes domain models (PRD Decisions #2, #9)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


# ---- AI-generated sub-field (immutable after generation) ----

class AiGeneratedNotes(BaseModel):
    """Validated output from the notes generation AI call."""

    model_config = {"frozen": True}

    summary: Annotated[str, StringConstraints(min_length=50, max_length=2000)]
    notable_questions: list[
        Annotated[str, StringConstraints(min_length=1, max_length=500)]
    ] = Field(default_factory=list, max_length=12)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    model: str = ""  # e.g., "claude-sonnet-4-6" — for audit


# ---- Student edits sub-field ----

class StudentEdits(BaseModel):
    """Student-annotated version — never read by L2 assembler."""

    model_config = {"frozen": True}

    summary: str | None = None
    annotations: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None


# ---- Top-level notes document ----

class Notes(BaseModel):
    """Full notes object stored inside a module document."""

    model_config = {"frozen": True}

    ai_generated: AiGeneratedNotes | None = None
    student_edits: StudentEdits = Field(default_factory=StudentEdits)
