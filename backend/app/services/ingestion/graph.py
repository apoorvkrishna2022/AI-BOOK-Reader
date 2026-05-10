"""Ingestion pipeline definition.

Nodes: parse_pdf → extract_structure → build_modules → create_modules → finalize_book

TOC leaves map 1:1 to modules. Text extraction is removed — PyMuPDF is used
only for TOC extraction. The tutor agent reads pages on-demand at tutoring time.

The pipeline is split into two phases to allow manual TOC editing between them:
  Phase 1 (run_extract_only):  parse_pdf + extract_structure → status='extracted'
  Phase 2 (run_modules_only):  build_modules + create_modules + finalize_book
"""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime

import structlog

from app.services.ingestion.pdf_reader import parse_pdf
from app.services.ingestion.state import IngestionState, ModuleDraft, TocEntry
from app.services.ingestion.structure import BookStructure, Section
from app.services.ingestion.toc import (
    collect_all_leaves_ordered,
    get_chapter_for_leaf,
)

logger = structlog.get_logger(__name__)

# Retry settings per node
_MAX_NODE_RETRIES = 3
_BACKOFF = [2, 8, 32]


async def _retry(coro_fn, *args, node_name: str, **kwargs):
    """Retry a coroutine with exponential backoff."""
    last_exc = None
    for attempt in range(_MAX_NODE_RETRIES):
        try:
            return await coro_fn(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "ingestion_node_retry",
                node=node_name,
                attempt=attempt,
                error=str(exc),
            )
            if attempt < _MAX_NODE_RETRIES - 1:
                await asyncio.sleep(_BACKOFF[min(attempt, len(_BACKOFF) - 1)])
    raise last_exc


# ---- Node implementations ----

async def node_parse_pdf(state: IngestionState) -> IngestionState:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, parse_pdf, state)


async def node_extract_structure(state: IngestionState) -> IngestionState:
    """Node 2 — extract book structure using the best available extractor.

    Populates both:
    - state.book_structure (new canonical BookStructure)
    - state.toc_entries    (existing TocEntry list, kept for node_build_modules)
    """
    from app.services.ingestion.extractors import get_extractor
    from app.services.ingestion.toc import extract_toc as _extract_toc_entries

    loop = asyncio.get_event_loop()

    # Extract canonical BookStructure
    def _run():
        extractor = get_extractor(state.doc)
        return extractor.extract(state.doc, state.page_count, state.raw_filename)

    book_structure = await loop.run_in_executor(None, _run)

    # Also populate toc_entries (used by node_build_modules) via existing logic
    intermediate = await loop.run_in_executor(None, _extract_toc_entries, state)

    return state.with_(
        book_structure=book_structure,
        toc_entries=intermediate.toc_entries,
    )


async def node_build_modules(state: IngestionState) -> IngestionState:
    """Build one module per TOC leaf — no text extraction, no AI calls."""
    leaves: list[TocEntry] = collect_all_leaves_ordered(state.toc_entries)
    all_drafts: list[ModuleDraft] = []
    chapter_sequences: dict[int, int] = {}

    for leaf in leaves:
        chapter_title, chapter_index = get_chapter_for_leaf(leaf, state.toc_entries)
        seq = chapter_sequences.get(chapter_index, 0) + 1
        chapter_sequences[chapter_index] = seq
        page_count = max(1, leaf.page_end - leaf.page_start + 1)
        all_drafts.append(
            ModuleDraft(
                title=leaf.title,
                chapter=chapter_title,
                chapter_index=chapter_index,
                sequence=seq,
                page_start=leaf.page_start,
                page_end=leaf.page_end,
                source_text="",
                summary="",
                key_concepts=[],
                estimated_read_time=max(1, page_count * 2),
                has_non_text_content=False,
            )
        )

    return state.with_(module_drafts=all_drafts)


async def node_create_modules(state: IngestionState, *, db) -> IngestionState:
    """Persist all module drafts to MongoDB."""
    from app.db.repositories.module_repository import ModuleRepository
    repo = ModuleRepository(db)
    now = datetime.utcnow()

    docs: list[dict] = []
    for draft in state.module_drafts:
        module_id = (
            f"book_{state.book_id}_ch{draft.chapter_index}_m{draft.sequence}"
        )
        doc = {
            "module_id": module_id,
            "book_id": state.book_id,
            "student_id": state.student_id,
            "title": draft.title,
            "sequence": draft.sequence,
            "chapter": draft.chapter,
            "chapter_index": draft.chapter_index,
            "page_start": draft.page_start,
            "page_end": draft.page_end,
            "source_text": draft.source_text,
            "summary": draft.summary,
            "prerequisites": [],
            "key_concepts": draft.key_concepts,
            "estimated_read_time": draft.estimated_read_time,
            "has_non_text_content": draft.has_non_text_content,
            "ingestion_warnings": draft.ingestion_warnings,
            "conversation_history": [],
            "current_page": None,
            "notes": None,
            "notes_generation_status": "idle",
            "notes_generation_started_at": None,
            "last_message_at": None,
            "created_at": now,
            "updated_at": now,
        }
        docs.append(doc)

    await repo.insert_many(docs)
    return state


async def node_finalize_book(state: IngestionState, *, db) -> IngestionState:
    """Set book status to ready and persist the final book_structure."""
    from app.db.repositories.book_repository import BookRepository
    repo = BookRepository(db)

    if state.book_structure:
        await repo.save_book_structure(state.book_id, state.book_structure.to_dict())

    await repo.set_status(
        state.book_id,
        "ready",
        module_count=len(state.module_drafts),
        ingestion_completed_at=datetime.utcnow(),
        ingestion_warnings=state.ingestion_warnings,
    )
    logger.info(
        "ingestion_completed",
        book_id=state.book_id,
        module_count=len(state.module_drafts),
        warnings=len(state.ingestion_warnings),
    )
    return state


def _structure_to_toc_entries(book_structure: BookStructure) -> list[TocEntry]:
    """Convert a BookStructure's section tree into TocEntry objects.

    This is needed when rebuilding modules from a saved BookStructure (Phase 2
    invoked independently of Phase 1) so that node_build_modules — which
    operates on TocEntry lists — can work normally.

    The Section tree is traversed recursively, preserving the level/child
    hierarchy and leaf flags.
    """

    def _convert(section: Section) -> TocEntry:
        children = [_convert(child) for child in section.children]
        entry = TocEntry(
            level=section.level,
            title=section.title,
            page_start=section.page_start,
            page_end=section.page_end,
            children=children,
            is_leaf=section.is_leaf,
        )
        return entry

    return [_convert(s) for s in book_structure.sections]


async def run_extract_only(state: IngestionState, *, db) -> IngestionState:
    """Phase 1: parse PDF and extract structure, then persist and set status='extracted'.

    Stops before module creation so the student can review and edit the TOC.
    """
    from app.db.repositories.book_repository import BookRepository
    repo = BookRepository(db)

    state = await _retry(node_parse_pdf, state, node_name="parse_pdf")
    state = await _retry(node_extract_structure, state, node_name="extract_structure")

    if state.book_structure:
        await repo.save_book_structure(state.book_id, state.book_structure.to_dict())
        await repo.set_status_extracted(
            state.book_id,
            title=state.book_structure.title or state.title,
            author=state.book_structure.author or state.author,
            page_count=state.page_count,
        )

    # Generate first-page thumbnail — non-fatal if it fails
    if state.doc is not None and state.page_count > 0:
        try:
            import fitz  # noqa: PLC0415 — deferred to keep top-level imports clean

            loop = asyncio.get_event_loop()

            def _render_thumbnail() -> str:
                page = state.doc[0]
                mat = fitz.Matrix(1.5, 1.5)
                pix = page.get_pixmap(matrix=mat, alpha=False)
                png_bytes = pix.tobytes("png")
                return base64.b64encode(png_bytes).decode("utf-8")

            thumbnail_b64 = await loop.run_in_executor(None, _render_thumbnail)
            await repo.save_thumbnail_b64(state.book_id, thumbnail_b64)
        except Exception as exc:
            logger.warning(
                "thumbnail_generation_failed",
                book_id=state.book_id,
                error=str(exc),
            )

    logger.info(
        "extraction_completed",
        book_id=state.book_id,
        page_count=state.page_count,
    )
    return state


async def run_modules_only(state: IngestionState, *, db) -> IngestionState:
    """Phase 2: build and persist modules from an already-populated state.

    state.toc_entries must be set by the caller before invoking this function.
    (For the two-phase flow, use _structure_to_toc_entries to populate them
    from a saved BookStructure before calling this.)
    """
    state = await _retry(node_build_modules, state, node_name="build_modules")
    state = await _retry(node_create_modules, state, db=db, node_name="create_modules")
    state = await _retry(node_finalize_book, state, db=db, node_name="finalize_book")
    return state


async def run_ingestion(state: IngestionState, *, db) -> IngestionState:
    """Execute the full ingestion pipeline (Phase 1 + Phase 2) sequentially.

    Delegates to run_extract_only then run_modules_only.  The toc_entries
    populated by node_extract_structure (inside run_extract_only) are already
    present on the state, so run_modules_only can proceed immediately.
    """
    state = await run_extract_only(state, db=db)

    # toc_entries was populated inside node_extract_structure.  If for any
    # reason it is absent (edge case), derive it from book_structure.
    if state.book_structure and not state.toc_entries:
        state = state.with_(toc_entries=_structure_to_toc_entries(state.book_structure))

    state = await run_modules_only(state, db=db)
    return state
