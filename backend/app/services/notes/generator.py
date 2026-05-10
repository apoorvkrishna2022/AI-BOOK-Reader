"""Notes generation service — per ARCHITECTURE.md §8.1.

Called by POST /modules/{id}/notes/generate (background task).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime

import structlog

from app.config import settings
from app.models.notes import AiGeneratedNotes
from app.services.ai import client as ai_client
from app.services.notes.prompts import NOTES_SYSTEM_PROMPT, NOTES_USER_PROMPT_TEMPLATE

logger = structlog.get_logger(__name__)


def format_transcript(conversation_history: list[dict]) -> str:
    """Format conversation as numbered turn lines for the notes prompt.

    Skips is_synthetic_opening and is_recap turns (per §8.1 + §14 risk table).
    """
    lines: list[str] = []
    counter = 1
    for turn in conversation_history:
        if turn.get("is_synthetic_opening") or turn.get("is_recap"):
            continue
        role = turn.get("role", "unknown").upper()
        content = turn.get("content", "")
        lines.append(f"{counter}. {role}: {content}")
        counter += 1
    return "\n".join(lines)


def _parse_notes_json_strict(raw: str) -> AiGeneratedNotes:
    """Parse and validate AI notes JSON output with Pydantic."""
    # Strip markdown code fences if present
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    data = json.loads(text)
    return AiGeneratedNotes(**data)


def _build_existing_notes_section(existing_notes: dict | None) -> str:
    """Format existing ai_generated notes for the incremental prompt, or empty string."""
    if not existing_notes:
        return ""
    ai = existing_notes.get("ai_generated") or {}
    summary = ai.get("summary", "")
    questions = ai.get("notable_questions", [])
    if not summary:
        return ""
    lines = ["EXISTING NOTES (from prior session — enrich, do not discard):", "---"]
    lines.append(f"Summary:\n{summary}")
    if questions:
        lines.append("Notable questions already captured:")
        for q in questions:
            lines.append(f"  - {q}")
    lines.append("---\n")
    return "\n".join(lines)


async def generate_notes_for_module(module_id: str, db) -> dict:
    """Generate or incrementally enrich AI notes for a module.

    - Skips if no real student turns exist.
    - When existing notes are present, passes them to the LLM so it only
      adds new information rather than regenerating from scratch.
    """
    from app.db.repositories.module_repository import ModuleRepository

    repo = ModuleRepository(db)
    module = await repo.get_by_id(module_id)

    if module is None:
        logger.error("notes_gen_module_not_found", module_id=module_id)
        return {"skipped": True, "reason": "module_not_found"}

    history = module.get("conversation_history", [])
    student_turn_count = sum(
        1 for t in history
        if t.get("role") == "user"
        and not t.get("is_synthetic_opening")
        and not t.get("is_recap")
    )

    # Need at least 1 real exchange (tutor + student reply)
    if student_turn_count < 1:
        return {"skipped": True, "reason": "insufficient_interaction"}

    await repo.set_notes_generation_status(
        module_id, "in_progress", started_at=datetime.utcnow()
    )

    existing_notes = module.get("notes") or {}
    existing_notes_section = _build_existing_notes_section(existing_notes)
    transcript = format_transcript(history)

    prompt = NOTES_USER_PROMPT_TEMPLATE.format(
        module_title=module["title"],
        existing_notes_section=existing_notes_section,
        conversation_transcript=transcript,
    )

    try:
        raw = await ai_client.complete(
            model=settings.ANTHROPIC_MODEL,
            system=NOTES_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1500,
        )
        parsed = _parse_notes_json_strict(raw)
    except Exception as exc:
        logger.error("notes_generation_failed", module_id=module_id, error=str(exc))
        await repo.set_notes_generation_status(module_id, "failed")
        return {"skipped": False, "error": str(exc)}

    now = datetime.utcnow()
    ai_notes_doc = {
        "summary": parsed.summary,
        "notable_questions": list(parsed.notable_questions),
        "generated_at": now,
        "model": settings.ANTHROPIC_MODEL,
    }

    has_student_edits = bool(existing_notes.get("student_edits"))
    await repo.write_ai_notes(
        module_id, ai_notes_doc, preserve_student_edits=has_student_edits
    )

    logger.info("notes_generation_completed", module_id=module_id)
    return {"skipped": False, "module_id": module_id}
