"""Synthetic opening message and session recap generators (US-04, US-05).

Both functions generate an AI turn, persist it to DB, and return the turn.
The turn is tagged with is_synthetic_opening or is_recap so downstream code
(notes generation, context capping) can identify and handle it correctly.
"""

from __future__ import annotations

from datetime import datetime

import structlog

from app.config import settings
from app.models.module import ConversationTurn, Module
from app.services.ai import client as ai_client
from app.services.context.prompts import NON_TEXT_INSTRUCTION, SYSTEM_PROMPT_TEMPLATE

logger = structlog.get_logger(__name__)


def _build_system_prompt(module: Module) -> str:
    """Build the tutoring system prompt with empty prior notes (L2 not needed here)."""
    key_concepts_bulleted = (
        "\n".join(f"- {c}" for c in module.key_concepts) or "- (none extracted)"
    )
    non_text_instruction = NON_TEXT_INSTRUCTION if module.has_non_text_content else ""
    return SYSTEM_PROMPT_TEMPLATE.format(
        module_title=module.title,
        chapter=module.chapter,
        sequence=module.sequence,
        has_non_text_content=str(module.has_non_text_content).lower(),
        non_text_content_instruction=non_text_instruction,
        key_concepts_bulleted=key_concepts_bulleted,
        prior_notes_block_or_NONE="NONE — generating opening message; prior notes omitted.",
        source_text=module.source_text,
    )


async def generate_opening_message(module: Module, db) -> ConversationTurn:
    """Generate and persist a proactive opening message (US-04).

    Called when conversation_history is empty.
    Returns a ConversationTurn with is_synthetic_opening=True.
    """
    system_prompt = _build_system_prompt(module)
    trigger_message = (
        "SYSTEM: This is the student's very first visit to this module. "
        "Generate the proactive 2–3 line opening message per the OPENING-MESSAGE BEHAVIOUR "
        "instructions in the system prompt. Maximum 80 words. Do not lecture."
    )

    text = await ai_client.complete(
        model=settings.ANTHROPIC_MODEL,
        system=system_prompt,
        messages=[{"role": "user", "content": trigger_message}],
        max_tokens=200,
    )

    turn = ConversationTurn(
        role="assistant",
        content=text,
        timestamp=datetime.utcnow(),
        is_synthetic_opening=True,
        is_recap=False,
    )

    from app.db.repositories.module_repository import ModuleRepository
    repo = ModuleRepository(db)
    await repo.append_single_turn(module.module_id, turn)

    logger.info("opening_message_generated", module_id=module.module_id)
    return turn


async def generate_recap_message(module: Module, db) -> ConversationTurn:
    """Generate and persist a session recap (US-05).

    Called when conversation_history is non-empty AND last message
    is older than RECAP_THRESHOLD_HOURS.
    Returns a ConversationTurn with is_recap=True.
    """
    system_prompt = _build_system_prompt(module)

    # Provide a few recent turns for context
    recent = module.conversation_history[-8:]
    context_lines = "\n".join(
        f"{t.role.upper()}: {t.content}" for t in recent
        if not t.is_synthetic_opening
    )

    trigger_message = (
        "SYSTEM: The student is returning to this module after more than "
        f"{settings.RECAP_THRESHOLD_HOURS} hours. Generate the one-paragraph "
        "recap per the RETURNING-SESSION RECAP instructions in the system prompt. "
        "3–5 sentences. Reference specific concepts from prior turns. "
        "Do not introduce new content.\n\n"
        f"RECENT CONVERSATION EXCERPT:\n{context_lines}"
    )

    text = await ai_client.complete(
        model=settings.ANTHROPIC_MODEL,
        system=system_prompt,
        messages=[{"role": "user", "content": trigger_message}],
        max_tokens=300,
    )

    turn = ConversationTurn(
        role="assistant",
        content=text,
        timestamp=datetime.utcnow(),
        is_synthetic_opening=False,
        is_recap=True,
    )

    from app.db.repositories.module_repository import ModuleRepository
    repo = ModuleRepository(db)
    await repo.append_single_turn(module.module_id, turn)

    logger.info("recap_message_generated", module_id=module.module_id)
    return turn
