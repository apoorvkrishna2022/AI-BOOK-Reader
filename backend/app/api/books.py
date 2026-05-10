"""Book endpoints.

  POST   /books                        Upload PDF → async extract-only
  GET    /books                        List all books for the student
  GET    /books/{book_id}/modules      Chapter→module tree (polling endpoint)
  PATCH  /books/{book_id}             Rename book
  DELETE /books/{book_id}             Delete book + modules + PDF file
  GET    /books/{book_id}/pdf         Serve the raw PDF
  GET    /books/{book_id}/structure   Return stored structure for TOC editor
  PUT    /books/{book_id}/structure   Save an edited structure
  POST   /books/{book_id}/process     Trigger Phase 2 (build modules)
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Request, UploadFile
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field, field_validator

from app.auth.deps import get_current_user
from app.config import settings
from app.db.client import get_db
from app.db.repositories.book_repository import BookRepository
from app.db.repositories.module_repository import ModuleRepository
from app.errors import FileTooLargeError, InvalidPdfError, NotFoundError, ValidationError
from app.models.api import ApiResponse
from app.models.structure import BookStructureIn
from app.models.user import User
from app.services.ingestion.runner import (
    run_extract_only_graph,
    run_modules_only_graph,
)
from app.services.structure_validator import validate_structure
from app.storage.local import delete_from_storage, read_storage, save_to_storage

router = APIRouter(tags=["books"])


class RenameBookRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank or whitespace only.")
        return v.strip()


def _get_db(request: Request) -> AsyncIOMotorDatabase:
    return get_db()


@router.get("/books", status_code=200)
async def list_books(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Return all books uploaded by the authenticated student.

    Includes per-book progress stats (modules_started, modules_completed)
    for books whose status is 'ready', fetched in a single bulk query.
    Books with status 'extracted' are included so the frontend can show
    the TOC review screen.
    """
    repo = BookRepository(db)
    docs = await repo.list_for_student(user.student_id)

    # Bulk-fetch progress counts for all ready books in one query
    module_repo = ModuleRepository(db)
    book_ids = [d["book_id"] for d in docs if d.get("status") == "ready"]
    progress_map = await module_repo.get_progress_stats_for_books(book_ids, user.student_id)

    books = [
        {
            "book_id": d["book_id"],
            "title": d["title"],
            "status": d["status"],
            "module_count": d.get("module_count", 0),
            "error_message": d.get("error_message"),
            "upload_timestamp": d.get("upload_timestamp"),
            "thumbnail_b64": d.get("thumbnail_b64"),
            "modules_started": progress_map.get(d["book_id"], {}).get("modules_started", 0),
            "modules_completed": progress_map.get(d["book_id"], {}).get("modules_completed", 0),
        }
        for d in docs
    ]
    return ApiResponse.ok({"books": books})


@router.post("/books", status_code=202)
async def upload_book(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Upload a PDF textbook and trigger async Phase 1 (extract-only).

    Returns 202 immediately with book_id and status=pending.
    Phase 1 sets status='extracted' when the TOC is ready for review.
    The student then edits the TOC and calls POST /books/{id}/process to
    trigger Phase 2 (module creation).
    """
    form = await request.form()
    file: UploadFile | None = form.get("file")  # type: ignore[assignment]

    if file is None:
        raise InvalidPdfError("No file provided. Send a PDF in the 'file' form field.")

    # Size check before reading
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > settings.MAX_UPLOAD_BYTES:
        raise FileTooLargeError(
            f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_BYTES // 1048576} MB."
        )

    # Validate content type
    ct = file.content_type or ""
    if "pdf" not in ct.lower() and not (file.filename or "").lower().endswith(".pdf"):
        # magic byte check in save_to_storage is authoritative
        pass

    # Persist file (validates magic bytes)
    storage_path = await save_to_storage(file)

    book_id = str(uuid.uuid4())
    raw_filename = file.filename or "uploaded.pdf"

    # Extract title from filename as fallback (real title extracted during ingestion)
    title = raw_filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").strip()

    repo = BookRepository(db)
    await repo.create_pending(
        student_id=user.student_id,
        book_id=book_id,
        raw_filename=raw_filename,
        title=title,
    )
    await repo.set_storage_path(book_id, storage_path)

    background_tasks.add_task(
        run_extract_only_graph,
        book_id=book_id,
        student_id=user.student_id,
        storage_path=storage_path,
        raw_filename=raw_filename,
    )

    return ApiResponse.ok({
        "book_id": book_id,
        "status": "pending",
        "module_count": 0,
        "title": title,
    })


@router.patch("/books/{book_id}", status_code=200)
async def rename_book(
    book_id: str,
    body: RenameBookRequest,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Rename a book the student owns."""
    repo = BookRepository(db)
    updated = await repo.rename_book(book_id, user.student_id, body.title)
    return ApiResponse.ok(updated)


@router.delete("/books/{book_id}", status_code=204)
async def delete_book(
    book_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> Response:
    """Delete a book and all its modules.

    Checks ownership, removes the book doc, removes all child module docs,
    and deletes the PDF file from storage. Returns 204 No Content.
    """
    book_repo = BookRepository(db)
    module_repo = ModuleRepository(db)

    storage_path = await book_repo.delete_book(book_id, user.student_id)
    await module_repo.delete_modules_for_book(book_id, user.student_id)

    if storage_path:
        delete_from_storage(storage_path)

    return Response(status_code=204)


@router.get("/books/{book_id}/modules", status_code=200)
async def get_book_modules(
    book_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Return the chapter→module hierarchy for a book.

    Also serves as the polling endpoint for ingestion status.
    When status='extracted', returns an empty chapters list so the frontend
    can detect Phase 1 completion and redirect to the TOC review screen.
    403 for another student's book (not 404).
    """
    book_repo = BookRepository(db)
    book = await book_repo.get_by_id_owned(book_id, user.student_id)

    chapters_data: list[dict] = []

    if book.get("status") == "ready":
        module_repo = ModuleRepository(db)
        modules = await module_repo.get_modules_for_book(book_id, user.student_id)
        chapters_data = _build_chapter_tree(modules)

    return ApiResponse.ok({
        "book_id": book["book_id"],
        "title": book["title"],
        "status": book["status"],
        "error_message": book.get("error_message"),
        "ingestion_warnings": book.get("ingestion_warnings", []),
        "chapters": chapters_data,
    })


@router.get("/books/{book_id}/thumbnail", status_code=200)
async def serve_book_thumbnail(
    book_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> Response:
    """Return a PNG thumbnail of the first page.

    Uses the cached base64 string if already generated; otherwise renders
    page 1 of the PDF on-demand, caches the result, and returns the bytes.
    """
    import asyncio
    import base64

    repo = BookRepository(db)
    book = await repo.get_by_id_owned(book_id, user.student_id)

    # Fast path: already generated
    thumbnail_b64 = book.get("thumbnail_b64")
    if thumbnail_b64:
        return Response(
            content=base64.b64decode(thumbnail_b64),
            media_type="image/png",
        )

    # Slow path: generate from PDF
    storage_path = book.get("storage_path", "")
    if not storage_path:
        raise NotFoundError("PDF not available for this book.")

    try:
        import fitz  # noqa: PLC0415
        pdf_bytes = read_storage(storage_path)

        def _render() -> bytes:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            page = doc[0]
            pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            png = pix.tobytes("png")
            doc.close()
            return png

        loop = asyncio.get_event_loop()
        png_bytes: bytes = await loop.run_in_executor(None, _render)
        cached_b64 = base64.b64encode(png_bytes).decode("utf-8")
        await repo.save_thumbnail_b64(book_id, cached_b64)
        return Response(content=png_bytes, media_type="image/png")
    except Exception as exc:
        raise NotFoundError(f"Could not generate thumbnail: {exc}") from exc


@router.get("/books/{book_id}/pdf", status_code=200)
async def serve_book_pdf(
    book_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> Response:
    """Serve the raw PDF bytes for a book the student owns."""
    repo = BookRepository(db)
    book = await repo.get_by_id_owned(book_id, user.student_id)
    storage_path = book.get("storage_path", "")
    if not storage_path:
        raise NotFoundError("PDF file not found for this book.")
    pdf_bytes = read_storage(storage_path)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@router.get("/books/{book_id}/structure", status_code=200)
async def get_book_structure(
    book_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Return the stored book_structure in the 2-level editor format.

    404 if Phase 1 has not completed yet (no structure stored).
    """
    repo = BookRepository(db)
    book = await repo.get_by_id_owned(book_id, user.student_id)

    structure_dict = book.get("book_structure")
    if not structure_dict:
        raise NotFoundError("Structure not yet extracted for this book.")

    chapters_out = _structure_dict_to_chapters(structure_dict)

    return ApiResponse.ok({
        "title": structure_dict.get("title") or book.get("title", ""),
        "author": structure_dict.get("author"),
        "total_pages": book.get("page_count") or structure_dict.get("total_pages", 0),
        "extraction_method": structure_dict.get("extraction_method", "unknown"),
        "confidence": structure_dict.get("confidence", 1.0),
        "chapters": chapters_out,
    })


@router.put("/books/{book_id}/structure", status_code=200)
async def update_book_structure(
    book_id: str,
    body: BookStructureIn,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Save an edited TOC structure.

    Allowed only when status in {extracted, ready, failed}.
    Returns validation errors (400-style payload) if the structure is invalid.
    """
    repo = BookRepository(db)
    book = await repo.get_by_id_owned(book_id, user.student_id)

    allowed_statuses = {"extracted", "ready", "failed"}
    if book["status"] not in allowed_statuses:
        raise ValidationError(
            f"Cannot edit structure when status is '{book['status']}'."
        )

    total_pages: int = book.get("page_count", 0)
    errors = validate_structure(body, total_pages)
    if errors:
        return ApiResponse(
            success=False,
            data=None,
            error={"code": "INVALID_STRUCTURE", "message": "; ".join(errors)},
        )

    structure_dict = _chapters_in_to_structure_dict(body, book)
    await repo.save_book_structure(book_id, structure_dict)

    return ApiResponse.ok({"saved": True})


@router.post("/books/{book_id}/process", status_code=202)
async def process_book(
    book_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Trigger Phase 2: build modules from the stored (possibly edited) structure.

    Only allowed when status='extracted'.
    """
    repo = BookRepository(db)
    book = await repo.get_by_id_owned(book_id, user.student_id)

    if book["status"] != "extracted":
        raise ValidationError(
            f"Cannot process book with status '{book['status']}'. "
            "Must be 'extracted'."
        )

    if not book.get("book_structure"):
        raise ValidationError("No structure saved. Cannot process.")

    background_tasks.add_task(
        run_modules_only_graph,
        book_id=book_id,
        student_id=user.student_id,
    )

    return ApiResponse.ok({"book_id": book_id, "status": "processing"})


# ---- Private helpers ----


def _build_chapter_tree(modules: list[dict]) -> list[dict]:
    """Group modules into chapters ordered by chapter_index, then sequence."""
    chapters: dict[int, dict] = {}

    for m in modules:
        ch_idx = m.get("chapter_index", 1)
        if ch_idx not in chapters:
            chapters[ch_idx] = {
                "chapter_index": ch_idx,
                "name": m.get("chapter", f"Chapter {ch_idx}"),
                "modules": [],
            }
        chapters[ch_idx]["modules"].append({
            "module_id": m["module_id"],
            "title": m["title"],
            "sequence": m["sequence"],
            "chapter": m.get("chapter", ""),
            "estimated_read_time": m.get("estimated_read_time", 1),
            "has_non_text_content": m.get("has_non_text_content", False),
            "page_start": m.get("page_start", 1),
            "page_end": m.get("page_end", 1),
            "current_page": m.get("current_page"),
            "last_message_at": m.get("last_message_at"),
        })

    return [chapters[k] for k in sorted(chapters.keys())]


def _structure_dict_to_chapters(structure_dict: dict) -> list[dict]:
    """Convert the internal BookStructure dict to the 2-level editor format.

    The internal format stores a potentially 3-level (or deeper) Section tree.
    We flatten it to exactly 2 levels:
      - Level-1 sections that have children → chapters; their leaf descendants
        (recursively collected) → sections.
      - Level-1 sections that are leaves themselves → single-section chapters
        (name equals the section title).
      - Any level-3+ sections are promoted to level-2 (flattened into their
        nearest level-1 ancestor's section list).
    """
    raw_sections: list[dict] = structure_dict.get("sections", [])
    chapters: list[dict] = []

    for raw in raw_sections:
        if raw.get("level", 1) != 1:
            # Skip non-top-level sections at the root (shouldn't happen normally)
            continue

        children: list[dict] = raw.get("children", [])
        is_leaf: bool = raw.get("is_leaf", len(children) == 0)

        if is_leaf:
            # Self-contained section — make it a single-section chapter
            chapters.append({
                "name": raw["title"],
                "sections": [
                    {
                        "title": raw["title"],
                        "page_start": raw["page_start"],
                        "page_end": raw["page_end"],
                        "start_heading": raw.get("start_heading") or raw["title"],
                    }
                ],
            })
        else:
            # Collect all leaf descendants (depth-first, in order)
            leaf_sections = _collect_leaf_sections(children)
            if not leaf_sections:
                # No leaves found — treat the chapter itself as a single section
                leaf_sections = [
                    {
                        "title": raw["title"],
                        "page_start": raw["page_start"],
                        "page_end": raw["page_end"],
                        "start_heading": raw.get("start_heading") or raw["title"],
                    }
                ]
            chapters.append({"name": raw["title"], "sections": leaf_sections})

    return chapters


def _collect_leaf_sections(sections: list[dict]) -> list[dict]:
    """Recursively collect all leaf sections in document order."""
    result: list[dict] = []
    for s in sections:
        children = s.get("children", [])
        is_leaf = s.get("is_leaf", len(children) == 0)
        if is_leaf:
            result.append({
                "title": s["title"],
                "page_start": s["page_start"],
                "page_end": s["page_end"],
                "start_heading": s.get("start_heading") or s["title"],
            })
        else:
            result.extend(_collect_leaf_sections(children))
    return result


def _chapters_in_to_structure_dict(body: BookStructureIn, book: dict) -> dict:
    """Convert the 2-level editor input to the internal BookStructure dict format.

    The internal format is compatible with BookStructure.from_dict():
    top-level sections represent chapters (level=1); their children are
    sections (level=2, is_leaf=True).
    """
    # Preserve metadata from the existing stored structure where available
    existing: dict = book.get("book_structure") or {}

    sections: list[dict] = []
    for chapter in body.chapters:
        child_sections: list[dict] = [
            {
                "level": 2,
                "title": sec.title,
                "page_start": sec.page_start,
                "page_end": sec.page_end,
                "start_heading": sec.start_heading or sec.title,
                "is_leaf": True,
                "children": [],
            }
            for sec in chapter.sections
        ]

        # Chapter page range spans its first section's start to last section's end
        chapter_page_start = chapter.sections[0].page_start
        chapter_page_end = chapter.sections[-1].page_end

        sections.append({
            "level": 1,
            "title": chapter.name,
            "page_start": chapter_page_start,
            "page_end": chapter_page_end,
            "start_heading": chapter.name,
            "is_leaf": False,
            "children": child_sections,
        })

    return {
        "title": existing.get("title") or book.get("title", ""),
        "author": existing.get("author") or book.get("author"),
        "total_pages": book.get("page_count") or existing.get("total_pages", 0),
        "extraction_method": existing.get("extraction_method", "manual"),
        "confidence": existing.get("confidence", 1.0),
        "sections": sections,
    }
