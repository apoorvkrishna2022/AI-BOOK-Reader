"""Base protocol for all structure extractors."""
from __future__ import annotations

from typing import Protocol

import fitz

from app.services.ingestion.structure import BookStructure


class StructureExtractor(Protocol):
    """Every extractor must implement this single method.

    Args:
        doc:          Open fitz.Document.
        total_pages:  Total page count of the document.
        raw_filename: Original filename, used as title fallback.

    Returns:
        BookStructure with all sections fully populated.

    Raises:
        NoTocError or equivalent if extraction is not possible.
    """

    def extract(
        self,
        doc: fitz.Document,
        total_pages: int,
        raw_filename: str,
    ) -> BookStructure: ...
