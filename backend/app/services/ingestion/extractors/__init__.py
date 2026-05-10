"""Pluggable structure extractor registry.

Usage:
    from app.services.ingestion.extractors import get_extractor
    extractor = get_extractor(doc)          # returns best available extractor
    book_structure = extractor.extract(doc, total_pages, raw_filename)
"""
from __future__ import annotations

import fitz

from app.services.ingestion.extractors.base import StructureExtractor
from app.services.ingestion.extractors.toc_bookmark import TocBookmarkExtractor
from app.services.ingestion.extractors.ai_inferred import AiInferredExtractor


def get_extractor(doc: fitz.Document) -> StructureExtractor:
    """Return the best extractor for this document.

    Strategy A (TocBookmarkExtractor) is used when the PDF has an embedded
    bookmark/outline tree. Strategy B (AiInferredExtractor) is used as fallback
    — currently raises NotImplementedError (to be implemented later).
    """
    if doc.get_toc(simple=False):
        return TocBookmarkExtractor()
    return AiInferredExtractor()
