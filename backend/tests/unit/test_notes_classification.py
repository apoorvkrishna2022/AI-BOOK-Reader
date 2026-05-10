"""Unit tests for notes generation transcript formatting.

Verifies that format_transcript() skips is_synthetic_opening and is_recap turns.
Per ARCHITECTURE.md §8.1 and §14 risk table.
"""

from __future__ import annotations

import pytest

from app.services.notes.generator import format_transcript


def _turn(role: str, content: str, synthetic: bool = False, recap: bool = False) -> dict:
    return {
        "role": role,
        "content": content,
        "timestamp": "2026-01-01T00:00:00",
        "is_synthetic_opening": synthetic,
        "is_recap": recap,
    }


class TestFormatTranscript:
    def test_skips_synthetic_opening(self):
        history = [
            _turn("assistant", "Welcome! I'm your tutor.", synthetic=True),
            _turn("user", "Can you explain the concept?"),
            _turn("assistant", "Sure! Here is the explanation."),
        ]
        result = format_transcript(history)
        assert "Welcome" not in result
        assert "Can you explain" in result
        assert "Sure! Here is" in result

    def test_skips_recap_turns(self):
        history = [
            _turn("user", "First question"),
            _turn("assistant", "First answer"),
            _turn("assistant", "Last time we covered X...", recap=True),
            _turn("user", "Ok, let's continue."),
            _turn("assistant", "Great, let's go."),
        ]
        result = format_transcript(history)
        assert "Last time we covered" not in result
        assert "First question" in result
        assert "Ok, let's continue" in result

    def test_numbered_turns(self):
        history = [
            _turn("user", "Question one"),
            _turn("assistant", "Answer one"),
            _turn("user", "Question two"),
            _turn("assistant", "Answer two"),
        ]
        result = format_transcript(history)
        lines = result.splitlines()
        assert lines[0].startswith("1.")
        assert lines[1].startswith("2.")
        assert lines[2].startswith("3.")
        assert lines[3].startswith("4.")

    def test_empty_history_returns_empty_string(self):
        result = format_transcript([])
        assert result == ""

    def test_all_synthetic_returns_empty_string(self):
        history = [
            _turn("assistant", "Welcome!", synthetic=True),
            _turn("assistant", "Recap...", recap=True),
        ]
        result = format_transcript(history)
        assert result == ""

    def test_role_label_in_output(self):
        history = [
            _turn("user", "My question"),
            _turn("assistant", "My answer"),
        ]
        result = format_transcript(history)
        assert "USER:" in result
        assert "ASSISTANT:" in result

    def test_counter_not_reset_by_skipped_turns(self):
        """Counter should increment continuously, not reset after skips."""
        history = [
            _turn("assistant", "Synthetic opener", synthetic=True),
            _turn("user", "Question one"),
            _turn("assistant", "Answer one"),
        ]
        result = format_transcript(history)
        lines = result.splitlines()
        # Should have turns 1 and 2 (synthetic was skipped)
        assert lines[0].startswith("1.")
        assert lines[1].startswith("2.")
