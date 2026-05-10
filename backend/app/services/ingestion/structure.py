"""Canonical BookStructure schema.

Any PDF structure extractor (TOC bookmark, AI-inferred, LlamaParse, etc.)
must produce a BookStructure. The ingestion pipeline only ever consumes
BookStructure — it does not care how it was produced.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Section:
    """One section/chapter/subsection of a book.

    level:         1 = top-level chapter, 2 = section, 3 = subsection
    title:         e.g. "1.2 Basic Classes of Functions"
    page_start:    1-indexed, inclusive. May equal previous section's page_end
                   when two sections share a page.
    page_end:      1-indexed, inclusive.
    start_heading: The exact heading text that marks where this section begins
                   on page_start. Defaults to title. Used by the tutor when a
                   page is shared with the previous section so it knows where
                   to start teaching.
    children:      Nested sub-sections (empty for leaf sections).
    is_leaf:       True when this section has no children (becomes one module).
    """

    level: int
    title: str
    page_start: int
    page_end: int
    start_heading: str = ""  # defaults to title in __post_init__
    children: list["Section"] = field(default_factory=list)
    is_leaf: bool = False

    def __post_init__(self) -> None:
        if not self.start_heading:
            self.start_heading = self.title

    def to_dict(self) -> dict:
        """Serialise to a plain dict for MongoDB round-tripping."""
        return {
            "level": self.level,
            "title": self.title,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "start_heading": self.start_heading,
            "is_leaf": self.is_leaf,
            "children": [child.to_dict() for child in self.children],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Section":
        """Reconstruct a Section from a plain dict (MongoDB round-trip)."""
        children = [cls.from_dict(c) for c in d.get("children", [])]
        return cls(
            level=d["level"],
            title=d["title"],
            page_start=d["page_start"],
            page_end=d["page_end"],
            start_heading=d.get("start_heading", d["title"]),
            children=children,
            is_leaf=d.get("is_leaf", len(children) == 0),
        )


@dataclass
class BookStructure:
    """Full structural description of a book, produced by a StructureExtractor.

    extraction_method: which extractor produced this
                       ("toc_bookmark" | "ai_inferred" | "llamaparse" | "unknown")
    confidence:        0.0-1.0. 1.0 for machine-readable TOC, lower for AI-inferred.
    """

    title: str
    author: str | None
    total_pages: int
    sections: list[Section]
    extraction_method: str = "unknown"
    confidence: float = 1.0

    def to_dict(self) -> dict:
        """Serialise to a plain dict for MongoDB round-tripping."""
        return {
            "title": self.title,
            "author": self.author,
            "total_pages": self.total_pages,
            "extraction_method": self.extraction_method,
            "confidence": self.confidence,
            "sections": [s.to_dict() for s in self.sections],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "BookStructure":
        """Reconstruct a BookStructure from a plain dict (MongoDB round-trip)."""
        sections = [Section.from_dict(s) for s in d.get("sections", [])]
        return cls(
            title=d.get("title", ""),
            author=d.get("author"),
            total_pages=d.get("total_pages", 0),
            sections=sections,
            extraction_method=d.get("extraction_method", "unknown"),
            confidence=d.get("confidence", 1.0),
        )
