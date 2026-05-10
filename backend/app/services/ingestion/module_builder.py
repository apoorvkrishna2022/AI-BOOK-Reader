"""AI call to generate module summary + key_concepts at ingestion time.

Per ARCHITECTURE.md §7.7.
"""

from __future__ import annotations

import json
import logging
import math

import structlog

from app.config import settings
from app.services.ai import client as ai_client
from app.services.context.prompts import MODULE_SUMMARY_PROMPT_TEMPLATE
from app.services.ingestion.state import ModuleDraft

logger = structlog.get_logger(__name__)


async def build_module_summary(draft: ModuleDraft) -> ModuleDraft:
    """Call Claude to populate summary + key_concepts on a draft.

    Returns an updated ModuleDraft (immutable — creates new object).
    Falls back to empty values on AI failure (ingestion must not be blocked).
    """
    if not draft.source_text.strip():
        return draft

    prompt = MODULE_SUMMARY_PROMPT_TEMPLATE.format(
        title=draft.title,
        source_text=draft.source_text[:8000],  # truncate for safety
    )

    try:
        raw = await ai_client.complete(
            model=settings.ANTHROPIC_MODEL,
            system="You are a precise JSON generator. Output only valid JSON.",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=600,
        )
        data = _parse_summary_json(raw, draft)
    except Exception as exc:
        logger.warning(
            "module_summary_ai_failed",
            title=draft.title,
            error=str(exc),
        )
        data = {"summary": "", "key_concepts": [], "estimated_read_time_minutes": draft.estimated_read_time}

    word_count = len(draft.source_text.split())
    est_read = max(1, math.ceil(word_count / 200))

    return ModuleDraft(
        title=draft.title,
        chapter=draft.chapter,
        chapter_index=draft.chapter_index,
        sequence=draft.sequence,
        page_start=draft.page_start,
        page_end=draft.page_end,
        source_text=draft.source_text,
        summary=data.get("summary", ""),
        key_concepts=data.get("key_concepts", []),
        estimated_read_time=data.get("estimated_read_time_minutes", est_read),
        has_non_text_content=draft.has_non_text_content,
        ingestion_warnings=draft.ingestion_warnings,
    )


def _parse_summary_json(raw: str, draft: ModuleDraft) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        logger.warning("module_summary_json_parse_error", title=draft.title, error=str(exc))
        return {"summary": "", "key_concepts": []}
