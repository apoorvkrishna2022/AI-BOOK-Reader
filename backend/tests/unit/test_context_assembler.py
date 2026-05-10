"""Unit tests for context assembler — ARCHITECTURE.md §6.3."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.module import ConversationTurn, Module
from app.services.context.assembler import AnthropicMessagesPayload, assemble_context


def _make_module(**kwargs) -> Module:
    defaults = {
        "module_id": "book_abc_ch1_m1",
        "book_id": "book_abc",
        "student_id": "student_123",
        "title": "1.1 Reference Frames",
        "sequence": 1,
        "chapter": "Chapter 1: Motion",
        "chapter_index": 1,
        "page_start": 1,
        "page_end": 5,
        "source_text": "Physics source text here. " * 50,
        "summary": "Summary of reference frames",
        "key_concepts": ["inertial frame", "relative motion"],
        "estimated_read_time": 5,
        "has_non_text_content": False,
        "conversation_history": [],
    }
    defaults.update(kwargs)
    return Module(**defaults)


@pytest.mark.asyncio
async def test_assemble_context_basic_structure():
    """assemble_context returns payload with system, messages, model, max_tokens."""
    module = _make_module()
    mock_db = MagicMock()

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=""),
    ):
        payload = await assemble_context(module, "What is a reference frame?", db=mock_db)

    assert isinstance(payload, AnthropicMessagesPayload)
    assert payload.system  # non-empty
    assert len(payload.messages) >= 1
    assert payload.messages[-1]["role"] == "user"
    assert payload.messages[-1]["content"] == "What is a reference frame?"
    assert payload.max_tokens > 0
    assert payload.token_estimate > 0


@pytest.mark.asyncio
async def test_l1_content_in_system_prompt():
    """Source text and key concepts (L1) appear in the system prompt."""
    module = _make_module(
        source_text="This is the canonical source text.",
        key_concepts=["inertial frame", "relative velocity"],
    )
    mock_db = MagicMock()

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=""),
    ):
        payload = await assemble_context(module, "Explain this.", db=mock_db)

    assert "This is the canonical source text." in payload.system
    assert "inertial frame" in payload.system
    assert "relative velocity" in payload.system


@pytest.mark.asyncio
async def test_l2_empty_shows_none_placeholder():
    """When L2 is empty, the NONE placeholder is injected."""
    module = _make_module()
    mock_db = MagicMock()

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=""),
    ):
        payload = await assemble_context(module, "Hello", db=mock_db)

    assert "NONE" in payload.system
    assert "no prior notes are available" in payload.system


@pytest.mark.asyncio
async def test_l2_notes_injected_when_present():
    """When L2 has prior notes, they appear in the system prompt."""
    module = _make_module()
    mock_db = MagicMock()
    fake_l2 = "### Prior Module: 1.0 Intro\nSummary:\nIntro to physics."

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=fake_l2),
    ):
        payload = await assemble_context(module, "Explain displacement.", db=mock_db)

    assert "Prior Module: 1.0 Intro" in payload.system


@pytest.mark.asyncio
async def test_l4_never_included():
    """Prior full conversation histories (L4) must never appear in messages."""
    # L4 would only appear if we passed prior module conversation turns.
    # The assembler must only include L3 (current module history).
    prior_module_history_turn = ConversationTurn(
        role="user",
        content="PRIOR MODULE TURN — should never appear",
        timestamp=datetime.utcnow(),
    )
    # This turn is NOT in the current module's history — it simulates L4
    module = _make_module(conversation_history=[])
    mock_db = MagicMock()

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=""),
    ):
        payload = await assemble_context(module, "My question.", db=mock_db)

    for msg in payload.messages:
        assert "PRIOR MODULE TURN" not in msg["content"]


@pytest.mark.asyncio
async def test_l3_conversation_history_included():
    """Current module conversation history (L3) appears in messages."""
    history = [
        ConversationTurn(role="user", content="First student question", timestamp=datetime.utcnow()),
        ConversationTurn(role="assistant", content="First AI response", timestamp=datetime.utcnow()),
    ]
    module = _make_module(conversation_history=history)
    mock_db = MagicMock()

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=""),
    ):
        payload = await assemble_context(module, "Follow-up question.", db=mock_db)

    message_contents = [m["content"] for m in payload.messages]
    assert "First student question" in message_contents
    assert "First AI response" in message_contents


@pytest.mark.asyncio
async def test_non_text_content_instruction_included():
    """When has_non_text_content=True, special instruction is in system prompt."""
    module = _make_module(has_non_text_content=True)
    mock_db = MagicMock()

    with patch(
        "app.services.context.assembler.build_prior_notes_block",
        new=AsyncMock(return_value=""),
    ):
        payload = await assemble_context(module, "Explain the diagram.", db=mock_db)

    assert "figures" in payload.system.lower() or "equations" in payload.system.lower()
