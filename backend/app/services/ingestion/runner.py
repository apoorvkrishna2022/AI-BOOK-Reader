"""Ingestion pipeline runners — wrap graph.py with error handling.

Each function is designed to be used as a FastAPI BackgroundTask after the
relevant HTTP handler returns to the client.

Entry points:
  run_ingestion_graph      — legacy full pipeline (Phase 1 + Phase 2 in one go)
  run_extract_only_graph   — Phase 1 only (parse PDF + extract structure)
  run_modules_only_graph   — Phase 2 only (build modules from saved structure)
"""

from __future__ import annotations

from datetime import datetime

import structlog

from app.db.client import get_db
from app.services.ingestion.graph import (
    _structure_to_toc_entries,
    run_extract_only,
    run_ingestion,
    run_modules_only,
)
from app.services.ingestion.state import IngestionState

logger = structlog.get_logger(__name__)


async def run_ingestion_graph(
    book_id: str,
    student_id: str,
    storage_path: str,
    raw_filename: str,
) -> None:
    """Top-level entry point for the full background ingestion (Phase 1 + Phase 2).

    Sets status=processing before starting, then status=ready on success
    or status=failed on terminal failure.
    """
    db = get_db()

    from app.db.repositories.book_repository import BookRepository
    repo = BookRepository(db)

    await repo.set_status(
        book_id,
        "processing",
        ingestion_started_at=datetime.utcnow(),
    )
    logger.info("ingestion_started", book_id=book_id)

    initial_state = IngestionState(
        book_id=book_id,
        student_id=student_id,
        storage_path=storage_path,
        raw_filename=raw_filename,
    )

    try:
        await run_ingestion(initial_state, db=db)
    except Exception as exc:
        logger.error(
            "ingestion_terminal_failure",
            book_id=book_id,
            error=str(exc),
        )
        await repo.set_status(
            book_id,
            "failed",
            error_message=str(exc),
        )


async def run_extract_only_graph(
    book_id: str,
    student_id: str,
    storage_path: str,
    raw_filename: str,
) -> None:
    """Background task: parse PDF and extract structure only.

    On success sets status='extracted'.
    On failure sets status='failed'.
    """
    db = get_db()

    from app.db.repositories.book_repository import BookRepository
    repo = BookRepository(db)

    await repo.set_status(
        book_id,
        "processing",
        ingestion_started_at=datetime.utcnow(),
    )
    logger.info("extract_only_started", book_id=book_id)

    initial_state = IngestionState(
        book_id=book_id,
        student_id=student_id,
        storage_path=storage_path,
        raw_filename=raw_filename,
    )

    try:
        await run_extract_only(initial_state, db=db)
    except Exception as exc:
        logger.error(
            "extract_only_failure",
            book_id=book_id,
            error=str(exc),
        )
        await repo.set_status(
            book_id,
            "failed",
            error_message=str(exc),
        )


async def run_modules_only_graph(
    book_id: str,
    student_id: str,
) -> None:
    """Background task: build modules from the book's stored book_structure.

    Expects the book document to have a populated book_structure field
    (set by run_extract_only_graph or PUT /books/{id}/structure).

    On success sets status='ready'.
    On failure sets status='failed'.

    Deletes any previously created modules before recreating them so that
    re-processing after a TOC edit always produces a clean result.
    """
    db = get_db()

    from app.db.repositories.book_repository import BookRepository
    from app.db.repositories.module_repository import ModuleRepository
    from app.services.ingestion.structure import BookStructure

    repo = BookRepository(db)
    module_repo = ModuleRepository(db)

    await repo.set_status(book_id, "processing")
    logger.info("modules_only_started", book_id=book_id)

    try:
        book = await repo.get_by_id(book_id)
        if book is None:
            raise ValueError(f"Book {book_id} not found.")

        structure_dict = book.get("book_structure")
        if not structure_dict:
            raise ValueError(f"Book {book_id} has no saved structure; cannot build modules.")

        page_count: int = book.get("page_count", 0)
        storage_path: str = book.get("storage_path", "")

        book_structure = BookStructure.from_dict(structure_dict)
        toc_entries = _structure_to_toc_entries(book_structure)

        state = IngestionState(
            book_id=book_id,
            student_id=student_id,
            storage_path=storage_path,
            raw_filename=book.get("raw_filename", ""),
            page_count=page_count,
            book_structure=book_structure,
            toc_entries=toc_entries,
        )

        # Remove stale modules before creating fresh ones
        await module_repo.delete_modules_for_book(book_id, student_id)

        await run_modules_only(state, db=db)

    except Exception as exc:
        logger.error(
            "modules_only_failure",
            book_id=book_id,
            error=str(exc),
        )
        await repo.set_status(
            book_id,
            "failed",
            error_message=str(exc),
        )
