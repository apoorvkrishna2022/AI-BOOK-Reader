"""Strategy A: extract structure from embedded PDF bookmark/outline tree.

Works for any digital PDF that has a machine-readable table of contents.
Confidence: 1.0 — the structure is authoritative.
"""
from __future__ import annotations

import fitz

from app.errors import NoTocError
from app.services.ingestion.structure import BookStructure, Section
from app.services.ingestion.toc import normalize_toc  # reuse existing logic


class TocBookmarkExtractor:
    """Reads the embedded PDF bookmark tree via PyMuPDF and converts it to
    a BookStructure.  This is a thin adapter over the existing normalize_toc()
    function — no logic is duplicated."""

    def extract(
        self,
        doc: fitz.Document,
        total_pages: int,
        raw_filename: str,
    ) -> BookStructure:
        raw_toc = doc.get_toc(simple=False)
        if not raw_toc:
            raise NoTocError("No bookmark tree found in PDF.")

        # Reuse the existing normalisation logic which returns list[TocEntry]
        toc_entries = normalize_toc(raw_toc, total_pages)
        if not toc_entries:
            raise NoTocError("TOC entries collapsed to zero after normalisation.")

        sections = _toc_entries_to_sections(toc_entries)

        # Extract title/author from PDF metadata
        meta = doc.metadata or {}
        title = meta.get("title", "").strip() or raw_filename.rsplit(".", 1)[0]
        author = meta.get("author", "").strip() or None

        return BookStructure(
            title=title,
            author=author,
            total_pages=total_pages,
            sections=sections,
            extraction_method="toc_bookmark",
            confidence=1.0,
        )


def _toc_entries_to_sections(toc_entries) -> list[Section]:
    """Convert TocEntry objects (from toc.py) to Section objects."""
    return [_convert(e) for e in toc_entries]


def _convert(entry) -> Section:
    return Section(
        level=entry.level,
        title=entry.title,
        page_start=entry.page_start,
        page_end=entry.page_end,
        start_heading=entry.title,  # default: heading matches title
        children=[_convert(c) for c in entry.children],
        is_leaf=entry.is_leaf,
    )
