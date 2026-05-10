"""Unit tests for cap_conversation_pairs() — ARCHITECTURE.md §6.5."""

from __future__ import annotations

from datetime import datetime

import pytest

from app.models.module import ConversationTurn
from app.services.context.conversation_cap import cap_conversation_pairs


def _turn(role: str, content: str, synthetic: bool = False, recap: bool = False) -> ConversationTurn:
    return ConversationTurn(
        role=role,
        content=content,
        timestamp=datetime.utcnow(),
        is_synthetic_opening=synthetic,
        is_recap=recap,
    )


def _make_pairs(n: int, offset: int = 0) -> list[ConversationTurn]:
    """Build n complete (user, assistant) pairs."""
    turns = []
    for i in range(n):
        turns.append(_turn("user", f"User message {i + offset}"))
        turns.append(_turn("assistant", f"Assistant response {i + offset}"))
    return turns


class TestCapConversationPairs:
    def test_empty_history(self):
        result = cap_conversation_pairs([], max_pairs=40)
        assert result == []

    def test_within_limit_returned_unchanged(self):
        history = _make_pairs(5)
        result = cap_conversation_pairs(history, max_pairs=40)
        assert len(result) == 10  # 5 pairs × 2

    def test_exact_limit(self):
        history = _make_pairs(40)
        result = cap_conversation_pairs(history, max_pairs=40)
        assert len(result) == 80

    def test_over_limit_trims_oldest(self):
        history = _make_pairs(45)  # 45 pairs = 90 turns
        result = cap_conversation_pairs(history, max_pairs=40)
        # Should keep newest 40 pairs = 80 turns
        assert len(result) == 80
        # Oldest turns (index 0..9 = pairs 0..4) should be gone
        assert result[0].content == "User message 5"

    def test_synthetic_opening_preserved_when_capped(self):
        opener = _turn("assistant", "Welcome to this module!", synthetic=True)
        pairs = _make_pairs(45, offset=0)
        history = [opener] + pairs
        result = cap_conversation_pairs(history, max_pairs=40)
        # Opener must always appear first
        assert result[0].is_synthetic_opening is True
        assert result[0].content == "Welcome to this module!"

    def test_recap_preserved_when_capped(self):
        recap = _turn("assistant", "Last time we covered X...", recap=True)
        pairs = _make_pairs(45)
        history = [recap] + pairs
        result = cap_conversation_pairs(history, max_pairs=40)
        assert result[0].is_recap is True

    def test_trailing_unpaired_user_preserved(self):
        history = _make_pairs(3)
        history.append(_turn("user", "Trailing question"))
        result = cap_conversation_pairs(history, max_pairs=40)
        assert result[-1].role == "user"
        assert result[-1].content == "Trailing question"

    def test_single_pair(self):
        history = [
            _turn("user", "Hello"),
            _turn("assistant", "Hi there"),
        ]
        result = cap_conversation_pairs(history, max_pairs=1)
        assert len(result) == 2

    def test_zero_max_pairs_returns_only_synthetic(self):
        opener = _turn("assistant", "Welcome!", synthetic=True)
        pairs = _make_pairs(5)
        history = [opener] + pairs
        result = cap_conversation_pairs(history, max_pairs=0)
        # Only the synthetic opener should remain
        assert len(result) == 1
        assert result[0].is_synthetic_opening is True

    def test_non_synthetic_first_not_re_added(self):
        """First turn that is not synthetic should not be doubled."""
        history = _make_pairs(2)
        result = cap_conversation_pairs(history, max_pairs=40)
        assert len(result) == 4
        # No duplicate first turn
        assert result.count(result[0]) == 1
