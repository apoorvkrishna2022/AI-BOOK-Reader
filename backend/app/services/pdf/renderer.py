"""Render a single PDF page to a base64-encoded PNG using PyMuPDF."""

from __future__ import annotations

import base64

import fitz  # PyMuPDF


def render_page_as_base64(pdf_path: str, page_num: int, dpi: int = 150) -> str:
    """Return base64-encoded PNG of page_num (1-indexed) from the PDF at pdf_path.

    Args:
        pdf_path: Absolute filesystem path to the PDF file.
        page_num: 1-indexed page number to render.
        dpi: Resolution for rendering. 150 dpi balances quality and token cost.

    Returns:
        Base64-encoded PNG string (UTF-8 decoded, no newlines).

    Raises:
        ValueError: If page_num is out of bounds for the document.
        FileNotFoundError: If pdf_path does not exist.
    """
    doc = fitz.open(pdf_path)
    try:
        total_pages = len(doc)
        if page_num < 1 or page_num > total_pages:
            raise ValueError(
                f"page_num {page_num} out of range [1, {total_pages}] for {pdf_path}"
            )
        # PyMuPDF uses 0-indexed pages
        page = doc[page_num - 1]
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        png_bytes = pix.tobytes("png")
    finally:
        doc.close()

    return base64.standard_b64encode(png_bytes).decode()
