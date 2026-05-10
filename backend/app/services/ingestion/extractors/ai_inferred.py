"""Strategy B: Fallback extractor for PDFs without an embedded TOC.

Returns a minimal blank BookStructure (a single chapter spanning the whole
book) that the student can edit in the TOC review screen before Phase 2
(module creation) is triggered.

Future enhancement: render the first N pages as images, call Claude Haiku to
infer the real chapter/section structure, and set extraction_method="ai_inferred"
with confidence=0.7.
"""
from __future__ import annotations

import fitz

from app.services.ingestion.structure import BookStructure, Section


class AiInferredExtractor:
    """Fallback extractor for PDFs without a bookmark tree.

    Returns a minimal blank BookStructure with a single chapter spanning the
    entire book.  The student can refine this structure in the TOC editor
    before triggering Phase 2 (module creation).

    extraction_method is set to "manual" and confidence to 0.0 to signal that
    the structure was not automatically inferred.
    """

    def extract(
        self,
        doc: fitz.Document,
        total_pages: int,
        raw_filename: str,
    ) -> BookStructure:
        """Return a blank editable BookStructure for PDFs that have no TOC.

        The returned structure contains a single section ("Chapter 1") that
        spans all pages of the document.  Title is taken from the PDF metadata
        when available; otherwise it is derived from the filename.
        """
        meta: dict = doc.metadata or {}
        title: str = (
            meta.get("title", "").strip()
            or raw_filename.rsplit(".", 1)[0]
            .replace("_", " ")
            .replace("-", " ")
            .strip()
            or "Untitled Book"
        )
        author: str | None = meta.get("author", "").strip() or None

        return BookStructure(
            title=title,
            author=author,
            total_pages=total_pages,
            sections=[
                Section(
                    level=1,
                    title="Chapter 1",
                    page_start=1,
                    page_end=total_pages,
                    is_leaf=True,
                )
            ],
            extraction_method="manual",
            confidence=0.0,
        )
