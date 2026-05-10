"""LangGraph ingestion state dataclass."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.services.ingestion.structure import BookStructure


@dataclass
class TocEntry:
    """A single normalised Table of Contents entry."""
    level: int
    title: str
    page_start: int
    page_end: int
    children: list["TocEntry"] = field(default_factory=list)
    is_leaf: bool = False


@dataclass
class ModuleDraft:
    """A module ready to be persisted."""
    title: str
    chapter: str
    chapter_index: int
    sequence: int
    page_start: int
    page_end: int
    source_text: str
    summary: str
    key_concepts: list[str]
    estimated_read_time: int
    has_non_text_content: bool
    ingestion_warnings: list[str] = field(default_factory=list)


@dataclass
class IngestionState:
    """Mutable state threaded through the LangGraph ingestion pipeline.

    LangGraph modifies this via .with_() pattern (returns new copy).
    """
    # Inputs
    book_id: str = ""
    student_id: str = ""
    storage_path: str = ""
    raw_filename: str = ""

    # After parse_pdf
    doc: Any = None  # fitz.Document — not serialisable; handled by checkpointer
    page_count: int = 0
    title: str = ""
    author: str | None = None

    # After extract_structure
    book_structure: BookStructure | None = None
    toc_entries: list[TocEntry] = field(default_factory=list)

    # After build_modules
    module_drafts: list[ModuleDraft] = field(default_factory=list)

    # Warnings accumulated during the run
    ingestion_warnings: list[str] = field(default_factory=list)

    def with_(self, **kwargs) -> "IngestionState":
        """Return a new IngestionState with the specified fields updated (immutable update)."""
        import copy
        new = copy.copy(self)
        for k, v in kwargs.items():
            object.__setattr__(new, k, v)
        return new
