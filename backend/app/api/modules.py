"""Module endpoints: GET /modules/{id}, POST /modules/{id}/messages."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.auth.deps import get_current_user
from app.config import settings
from app.db.client import get_db
from app.db.repositories.book_repository import BookRepository
from app.db.repositories.module_repository import ModuleRepository
from app.errors import BookNotReadyError, ValidationError
from app.models.api import ApiResponse, SendMessageRequest
from app.models.module import ConversationTurn, Module
from app.models.user import User
from app.services.opening_message.generator import (
    generate_opening_message,
    generate_recap_message,
)

router = APIRouter(tags=["modules"])


def _get_db(request: Request) -> AsyncIOMotorDatabase:
    return get_db()


def _doc_to_module(doc: dict) -> Module:
    """Deserialise a raw MongoDB document into a Module model."""
    history = [
        ConversationTurn(**t) if not isinstance(t, ConversationTurn) else t
        for t in doc.get("conversation_history", [])
    ]
    return Module(
        module_id=doc["module_id"],
        book_id=doc["book_id"],
        student_id=doc["student_id"],
        title=doc["title"],
        sequence=doc["sequence"],
        chapter=doc["chapter"],
        chapter_index=doc.get("chapter_index", 1),
        page_start=doc.get("page_start", 1),
        page_end=doc.get("page_end", 1),
        source_text=doc.get("source_text", ""),
        summary=doc.get("summary", ""),
        current_page=doc.get("current_page"),
        prerequisites=doc.get("prerequisites", []),
        key_concepts=doc.get("key_concepts", []),
        estimated_read_time=doc.get("estimated_read_time", 1),
        has_non_text_content=doc.get("has_non_text_content", False),
        ingestion_warnings=doc.get("ingestion_warnings", []),
        conversation_history=history,
        notes=doc.get("notes"),
        notes_generation_status=doc.get("notes_generation_status", "idle"),
        notes_generation_started_at=doc.get("notes_generation_started_at"),
        last_message_at=doc.get("last_message_at"),
        created_at=doc.get("created_at", datetime.utcnow()),
        updated_at=doc.get("updated_at", datetime.utcnow()),
    )


@router.get("/modules/{module_id}", status_code=200)
async def get_module(
    module_id: str,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Return the full module object.

    Side effects:
    - If conversation_history is empty: generate and persist synthetic opening (US-04).
    - If non-empty and last message > RECAP_THRESHOLD_HOURS old: generate recap (US-05).
    - Returns 409 if book is still processing (US-05 AC bullet 5).
    """
    module_repo = ModuleRepository(db)
    doc = await module_repo.get_by_id_owned(module_id, user.student_id)

    # Check parent book status
    book_repo = BookRepository(db)
    book = await book_repo.get_by_id(doc["book_id"])
    if book and book.get("status") in ("pending", "processing"):
        raise BookNotReadyError()

    module = _doc_to_module(doc)
    new_turn: ConversationTurn | None = None

    if not module.conversation_history:
        # US-04: first visit — generate synthetic opening
        new_turn = await generate_opening_message(module, db)
    elif _should_generate_recap(module):
        # US-05: returning after threshold
        new_turn = await generate_recap_message(module, db)

    # Reload fresh document if we generated a new turn
    if new_turn is not None:
        fresh_doc = await module_repo.get_by_id(module_id)
        if fresh_doc:
            module = _doc_to_module(fresh_doc)

    return ApiResponse.ok(_module_to_response(module))


def _should_generate_recap(module: Module) -> bool:
    """True if the last message is older than RECAP_THRESHOLD_HOURS."""
    if module.last_message_at is None:
        return False
    now = datetime.now(tz=timezone.utc)
    last = module.last_message_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    diff_hours = (now - last).total_seconds() / 3600
    return diff_hours > settings.RECAP_THRESHOLD_HOURS


def _module_to_response(module: Module) -> dict:
    return module.model_dump(mode="json")


@router.post("/modules/{module_id}/messages", status_code=200)
async def send_message(
    module_id: str,
    body: SendMessageRequest,
    request: Request,
    db: AsyncIOMotorDatabase = Depends(_get_db),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    """Core tutoring endpoint — assembles L1+L2+L3, calls AI, persists both turns.

    Validation per US-06:
    - Empty message → 400 EMPTY_MESSAGE
    - > 2000 chars → 400 MESSAGE_TOO_LONG
    Both handled by Pydantic SendMessageRequest (min_length=1, max_length=2000).
    """
    message = body.message.strip()
    if not message:
        raise ValidationError("Message cannot be empty.")

    module_repo = ModuleRepository(db)
    doc = await module_repo.get_by_id_owned(module_id, user.student_id)
    module = _doc_to_module(doc)

    from app.services.tutor.agent import run_tutor_turn

    # Run the Socratic tutor agent (tool-use loop)
    ai_text = await run_tutor_turn(module, message, db=db)

    now = datetime.utcnow()
    student_turn = ConversationTurn(
        role="user",
        content=message,
        timestamp=now,
    )
    assistant_turn = ConversationTurn(
        role="assistant",
        content=ai_text,
        timestamp=now,
    )

    # Atomically persist both turns before returning (US-06 AC bullet 3)
    await module_repo.append_conversation_turns(module_id, student_turn, assistant_turn)

    return ApiResponse.ok({
        "role": "assistant",
        "content": ai_text,
        "timestamp": now.isoformat(),
        "module_id": module_id,
    })
