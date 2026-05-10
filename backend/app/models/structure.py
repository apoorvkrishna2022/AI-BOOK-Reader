"""Pydantic models for the TOC structure editor API (Phase 1 & 2).

These models define the 2-level (chapters → sections) representation used
by the GET /books/{id}/structure and PUT /books/{id}/structure endpoints.
The internal BookStructure dataclass uses a nested Section tree; these models
provide the flattened, editor-friendly view.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator


class StructureSectionIn(BaseModel):
    """One section within a chapter, as submitted by the editor."""

    title: str = Field(..., min_length=1, max_length=200)
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    start_heading: str | None = None

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("title must not be blank or whitespace only.")
        return stripped

    @model_validator(mode="after")
    def page_start_le_page_end(self) -> "StructureSectionIn":
        if self.page_start > self.page_end:
            raise ValueError(
                f"page_start ({self.page_start}) must be <= page_end ({self.page_end})."
            )
        return self


class StructureChapterIn(BaseModel):
    """One chapter with at least one section, as submitted by the editor."""

    name: str = Field(..., min_length=1, max_length=200)
    sections: list[StructureSectionIn] = Field(..., min_length=1)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("name must not be blank or whitespace only.")
        return stripped


class BookStructureIn(BaseModel):
    """Full structure payload sent by the editor (PUT /books/{id}/structure)."""

    chapters: list[StructureChapterIn] = Field(..., min_length=1)


# ---- Output models (GET /books/{id}/structure) ----


class StructureSectionOut(BaseModel):
    """One section as returned to the editor."""

    title: str
    page_start: int
    page_end: int
    start_heading: str | None


class StructureChapterOut(BaseModel):
    """One chapter as returned to the editor."""

    name: str
    sections: list[StructureSectionOut]


class BookStructureOut(BaseModel):
    """Full structure response payload."""

    title: str
    author: str | None
    total_pages: int
    chapters: list[StructureChapterOut]
    extraction_method: str
    confidence: float
