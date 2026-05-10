"""Notes endpoints:
  GET    /modules/{id}/notes
  POST   /modules/{id}/notes/generate
  PUT    /modules/{id}/notes
"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.auth.deps import get_current_user
from app.db.client import get_db
from app.db.repositories.module_repository import ModuleRepository
from app.errors import ConflictError, ValidationError
from app.models.api import ApiResponse, UpdateNotesRequest
from app.models.user import User
from app.services.notes.generator import generate_notes_for_module

router = APIRouter(tags=["notes"])


def _get_db(request: Request) -> AsyncIOMotorDatabase:
    return get_db()


@router.get("/modules/{module_id}/notes", status_code=200)
async def get_notes(
    module_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Return notes or {"notes": null} — never 404 (US-09 AC bullet 2)."""
    repo = ModuleRepository(db)
    doc = await repo.get_by_id_owned(module_id, user.student_id)
    notes = doc.get("notes")
    return ApiResponse.ok({"notes": notes})


@router.post("/modules/{module_id}/notes/generate", status_code=202)
async def generate_notes(
    module_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Trigger async notes generation (US-08).

    Idempotent: if already in_progress, returns 202 without re-enqueueing.
    Skips if < 2 student turns in history.
    """
    repo = ModuleRepository(db)
    doc = await repo.get_by_id_owned(module_id, user.student_id)

    history = doc.get("conversation_history", [])
    student_turn_count = sum(
        1 for t in history
        if t.get("role") == "user"
        and not t.get("is_synthetic_opening")
        and not t.get("is_recap")
    )

    if student_turn_count < 1:
        return ApiResponse.ok({
            "module_id": module_id,
            "status": "skipped",
            "reason": "insufficient_interaction",
        })

    current_status = doc.get("notes_generation_status", "idle")

    # Idempotency: skip if a generation started less than 3 minutes ago.
    # Treat as stale (failed silently) if it's been longer — allow retry.
    if current_status == "in_progress":
        started_at = doc.get("notes_generation_started_at")
        if started_at and (datetime.utcnow() - started_at) < timedelta(minutes=3):
            return ApiResponse.ok({"module_id": module_id, "status": "in_progress"})

    # Mark in_progress before enqueueing so race-condition handler sees it
    await repo.set_notes_generation_status(
        module_id, "in_progress", started_at=datetime.utcnow()
    )

    background_tasks.add_task(generate_notes_for_module, module_id, db)

    return ApiResponse.ok({"module_id": module_id, "status": "in_progress"})


@router.put("/modules/{module_id}/notes", status_code=200)
async def update_notes(
    module_id: str,
    body: UpdateNotesRequest,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Update student_edits sub-field only. Never touches ai_generated (US-10).

    Returns 409 if no ai_generated exists yet.
    """
    # Validate annotation lengths
    for ann in body.annotations:
        if len(ann) > 500:
            raise ValidationError("Each annotation must be at most 500 characters.")
    if len(body.annotations) > 50:
        raise ValidationError("Annotations array must contain at most 50 entries.")

    repo = ModuleRepository(db)
    doc = await repo.get_by_id_owned(module_id, user.student_id)

    notes = doc.get("notes") or {}
    if not notes.get("ai_generated"):
        raise ConflictError(
            "Notes have not been generated for this module yet. "
            "Call POST /modules/{id}/notes/generate first."
        )

    updated_doc = await repo.write_student_edits(
        module_id,
        summary=body.summary,
        annotations=body.annotations,
    )

    return ApiResponse.ok({"notes": updated_doc.get("notes") if updated_doc else None})
