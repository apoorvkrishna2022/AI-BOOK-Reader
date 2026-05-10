"""Context assembly for POST /modules/{id}/messages.

Implements assemble_context() and build_prior_notes_block() exactly as
specified in ARCHITECTURE.md §6.3 and §6.4.
"""

from __future__ import annotations

import asyncio
import logging
from time import monotonic

import structlog

from app.config import settings
from app.models.module import ConversationTurn, Module
from app.services.ai.token_estimator import estimate_tokens_offline
from app.services.context.conversation_cap import cap_conversation_pairs
from app.services.context.prompts import NON_TEXT_INSTRUCTION, SYSTEM_PROMPT_TEMPLATE

logger = structlog.get_logger(__name__)


class AnthropicMessagesPayload:
    """Value object returned by assemble_context."""

    __slots__ = ("model", "system", "messages", "max_tokens", "token_estimate")

    def __init__(
        self,
        model: str,
        system: str,
        messages: list[dict],
        max_tokens: int,
        token_estimate: int,
    ) -> None:
        self.model = model
        self.system = system
        self.messages = messages
        self.max_tokens = max_tokens
        self.token_estimate = token_estimate


async def assemble_context(
    module: Module,
    student_message: str,
    *,
    db,
) -> AnthropicMessagesPayload:
    """Assemble L1 + L2 + L3 context for an AI call.

    Per ARCHITECTURE.md §6.3. L4 is never included.
    """
    # ---- L1: source_text + key_concepts (always) ----
    key_concepts_bulleted = (
        "\n".join(f"- {c}" for c in module.key_concepts)
        or "- (none extracted)"
    )
    non_text_instruction = NON_TEXT_INSTRUCTION if module.has_non_text_content else ""

    # ---- L2: prior modules' ai_generated notes ----
    prior_notes_block = await build_prior_notes_block(
        db,
        student_id=module.student_id,
        book_id=module.book_id,
        current_chapter_index=module.chapter_index,
        current_sequence=module.sequence,
    )
    prior_notes_str = (
        prior_notes_block
        or "NONE — this is an early module; no prior notes are available yet."
    )

    # ---- System prompt ----
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        module_title=module.title,
        chapter=module.chapter,
        sequence=module.sequence,
        has_non_text_content=str(module.has_non_text_content).lower(),
        non_text_content_instruction=non_text_instruction,
        key_concepts_bulleted=key_concepts_bulleted,
        prior_notes_block_or_NONE=prior_notes_str,
        source_text=module.source_text,
    )

    # ---- L3: conversation_history capped at MAX_CONVERSATION_PAIRS ----
    capped_history = cap_conversation_pairs(
        module.conversation_history,
        max_pairs=settings.MAX_CONVERSATION_PAIRS,
    )

    # Anthropic Messages API: only role=user/assistant; system goes in `system` param
    api_messages: list[dict] = [
        {"role": turn.role, "content": turn.content}
        for turn in capped_history
        if turn.role in ("user", "assistant")
    ]
    api_messages.append({"role": "user", "content": student_message})

    # ---- Token budget check ----
    estimate = estimate_tokens_offline(system_prompt) + sum(
        estimate_tokens_offline(m["content"]) for m in api_messages
    )

    if estimate > settings.CONTEXT_TOKEN_WARN_THRESHOLD:
        logger.warning(
            "context_token_estimate_high",
            module_id=module.module_id,
            estimate=estimate,
            threshold=settings.CONTEXT_TOKEN_WARN_THRESHOLD,
        )

    if estimate > settings.CONTEXT_TOKEN_HARD_LIMIT:
        # Defensive trim: drop oldest L3 pairs in 5-pair steps until under limit.
        api_messages = _trim_until_under(
            api_messages, settings.CONTEXT_TOKEN_HARD_LIMIT, system_prompt
        )
        estimate = estimate_tokens_offline(system_prompt) + sum(
            estimate_tokens_offline(m["content"]) for m in api_messages
        )

    return AnthropicMessagesPayload(
        model=settings.ANTHROPIC_MODEL,
        system=system_prompt,
        messages=api_messages,
        max_tokens=settings.ANTHROPIC_MAX_OUTPUT_TOKENS,
        token_estimate=estimate,
    )


async def build_prior_notes_block(
    db,
    *,
    student_id: str,
    book_id: str,
    current_chapter_index: int,
    current_sequence: int,
) -> str:
    """Fetch all prior module notes with bounded race-condition wait.

    Per ARCHITECTURE.md §6.4 + §12.1.
    Reads ONLY notes.ai_generated — never student_edits.
    """
    from app.db.repositories.module_repository import ModuleRepository

    repo = ModuleRepository(db)
    prior_docs = await repo.get_prior_module_ids_ordered(
        student_id=student_id,
        book_id=book_id,
        current_chapter_index=current_chapter_index,
        current_sequence=current_sequence,
    )

    if not prior_docs:
        return ""

    # Resolve each prior module's notes in parallel with bounded wait
    resolved = await asyncio.gather(
        *[
            _fetch_prior_module_notes_with_wait(
                db,
                module_doc=doc,
                timeout_seconds=settings.NOTES_RACE_TIMEOUT_SECONDS,
            )
            for doc in prior_docs
        ]
    )

    parts: list[str] = []
    for doc, ai_notes in zip(prior_docs, resolved):
        if ai_notes is None:
            continue
        questions_raw = ai_notes.get("notable_questions", [])[:5]  # cap to 5 per module
        questions = "\n".join(f"    - {q}" for q in questions_raw)
        parts.append(
            f"### Prior Module: {doc['title']} (Chapter: {doc['chapter']})\n"
            f"Summary:\n{ai_notes['summary']}\n"
            f"Notable questions previously asked:\n"
            f"{questions or '    - (none recorded)'}"
        )

    return "\n\n".join(parts)


async def _fetch_prior_module_notes_with_wait(
    db,
    *,
    module_doc: dict,
    timeout_seconds: int,
) -> dict | None:
    """Return ai_generated notes for a prior module, waiting briefly if in-progress.

    Per ARCHITECTURE.md §12.1.
    """
    from app.db.repositories.module_repository import ModuleRepository

    # Fast path: already done (notes present in the projected doc).
    notes = module_doc.get("notes") or {}
    ai_notes = notes.get("ai_generated")
    if ai_notes:
        return ai_notes

    status = module_doc.get("notes_generation_status", "idle")

    # Only wait if generation is actively in progress
    if status != "in_progress":
        return None

    repo = ModuleRepository(db)
    module_id = module_doc["module_id"]
    deadline = monotonic() + timeout_seconds

    while monotonic() < deadline:
        await asyncio.sleep(0.25)
        fresh = await repo.get_by_id(module_id)
        if fresh is None:
            break
        fresh_notes = (fresh.get("notes") or {}).get("ai_generated")
        if fresh_notes:
            return fresh_notes
        fresh_status = fresh.get("notes_generation_status", "idle")
        if fresh_status in ("failed", "idle"):
            break  # dead job — stop waiting

    logger.info(
        "l2_skip_pending_notes",
        module_id=module_id,
        status=status,
    )
    return None


def _trim_until_under(
    api_messages: list[dict],
    hard_limit: int,
    system_prompt: str,
) -> list[dict]:
    """Drop oldest message pairs (non-system) in 5-pair steps until under hard_limit."""
    messages = list(api_messages)  # new list — immutable input
    while True:
        estimate = estimate_tokens_offline(system_prompt) + sum(
            estimate_tokens_offline(m["content"]) for m in messages
        )
        if estimate <= hard_limit:
            break
        # Drop up to 10 oldest messages (5 pairs) — leave at least the newest user msg
        drop = min(10, max(0, len(messages) - 1))
        if drop == 0:
            break
        messages = messages[drop:]
    return messages
