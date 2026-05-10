"""Unit tests for token estimator — ARCHITECTURE.md §6.6."""

from __future__ import annotations

import pytest

from app.services.ai.token_estimator import estimate_tokens_offline


class TestOfflineTokenEstimator:
    def test_empty_string_returns_one(self):
        assert estimate_tokens_offline("") == 1

    def test_short_text(self):
        text = "Hello world"
        result = estimate_tokens_offline(text)
        assert result >= 1
        assert result <= len(text)

    def test_long_english_text(self):
        # ~1000 chars of English text
        text = "The quick brown fox jumps over the lazy dog. " * 22
        result = estimate_tokens_offline(text)
        # Should be roughly len(text) / 3.5
        import math
        expected = math.ceil(len(text) / 3.5)
        assert result == expected

    def test_formula(self):
        """Verify the formula max(1, ceil(len(text) / 3.5)) directly."""
        import math
        for text in ["a", "ab", "abc", "Hello, world!", "x" * 1000]:
            expected = max(1, math.ceil(len(text) / 3.5))
            assert estimate_tokens_offline(text) == expected

    def test_single_character(self):
        result = estimate_tokens_offline("x")
        assert result == 1  # max(1, ceil(1/3.5)) = max(1, 1) = 1

    def test_seven_characters(self):
        result = estimate_tokens_offline("1234567")
        import math
        assert result == math.ceil(7 / 3.5)  # = 2
