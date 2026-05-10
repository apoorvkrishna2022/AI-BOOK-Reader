"""PyMuPDF wrapper for PDF parsing per ARCHITECTURE.md §7.3."""

from __future__ import annotations

import re

import fitz  # PyMuPDF

from app.errors import InvalidPdfError
from app.services.ingestion.state import IngestionState
from app.storage.local import read_storage

_ARTIFACT_PATTERN = re.compile(r"^\s*(figure|fig\.|table|equation|eq\.)\s*\d*[\.\:]?\s*$", re.IGNORECASE)


def parse_pdf(state: IngestionState) -> IngestionState:
    """Node 1 — open PDF with PyMuPDF, validate magic bytes, extract metadata.

    PDFs without an embedded TOC are accepted. The extractor selection in
    node_extract_structure will fall back to AiInferredExtractor for those.
    """
    pdf_bytes = read_storage(state.storage_path)

    if pdf_bytes[:4] != b"%PDF":
        raise InvalidPdfError("Not a PDF file.")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    metadata = doc.metadata or {}
    title = metadata.get("title", "").strip() or _fallback_title(state.raw_filename)
    author = metadata.get("author", "").strip() or None

    return state.with_(
        doc=doc,
        page_count=len(doc),
        title=title,
        author=author,
    )


def extract_text_for_section(doc: fitz.Document, page_start: int, page_end: int) -> tuple[str, bool]:
    """Extract plain text from page_start..page_end (1-indexed, inclusive).

    Returns (text, has_non_text_content).
    Strips image/table artefact lines per PRD Decision #8.
    """
    pages: list[str] = []
    has_non_text = False

    for page_num in range(page_start - 1, page_end):
        if page_num >= len(doc):
            break
        page = doc.load_page(page_num)

        if page.get_images() or _has_tables(page):
            has_non_text = True

        text = page.get_text("text")
        text = _strip_artifact_lines(text)
        pages.append(text)

    return "\n".join(pages), has_non_text


def _has_tables(page: fitz.Page) -> bool:
    try:
        tables = page.find_tables()
        return bool(tables and len(tables.tables) > 0)
    except Exception:
        return False


def _strip_artifact_lines(text: str) -> str:
    """Remove obvious figure/table caption-only lines."""
    cleaned: list[str] = []
    for line in text.splitlines():
        if not _ARTIFACT_PATTERN.match(line):
            cleaned.append(line)
    return "\n".join(cleaned)


def _fallback_title(raw_filename: str) -> str:
    """Use the filename (without extension) as book title."""
    name = raw_filename.rsplit(".", 1)[0] if "." in raw_filename else raw_filename
    return name.replace("_", " ").replace("-", " ").strip() or "Untitled Book"


def count_words(text: str) -> int:
    return len(text.split())
