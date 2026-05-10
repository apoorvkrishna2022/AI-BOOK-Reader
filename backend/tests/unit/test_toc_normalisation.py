"""Unit tests for TOC normalisation — ARCHITECTURE.md §7.4."""

from __future__ import annotations

import pytest

from app.services.ingestion.toc import (
    collect_all_leaves_ordered,
    normalize_toc,
)


class TestNormalizeToc:
    def test_empty_toc_returns_empty(self):
        result = normalize_toc([], total_pages=100)
        assert result == []

    def test_flat_toc_fallback(self):
        """All level-1 entries → flat fallback where each is a leaf."""
        raw = [
            [1, "Chapter 1", 1, {}],
            [1, "Chapter 2", 10, {}],
            [1, "Chapter 3", 20, {}],
        ]
        result = normalize_toc(raw, total_pages=30)
        assert len(result) == 3
        for entry in result:
            assert entry.is_leaf is True
            assert entry.level == 1

    def test_hierarchical_toc_leaf_detection(self):
        """Level-2 entries under a level-1 parent are leaves; level-1 is not."""
        raw = [
            [1, "Chapter 1", 1, {}],
            [2, "1.1 Section A", 2, {}],
            [2, "1.2 Section B", 8, {}],
            [1, "Chapter 2", 15, {}],
            [2, "2.1 Section C", 16, {}],
        ]
        result = normalize_toc(raw, total_pages=25)
        leaves = collect_all_leaves_ordered(result)
        leaf_titles = [l.title for l in leaves]
        assert "1.1 Section A" in leaf_titles
        assert "1.2 Section B" in leaf_titles
        assert "2.1 Section C" in leaf_titles
        assert "Chapter 1" not in leaf_titles
        assert "Chapter 2" not in leaf_titles

    def test_page_end_computed_correctly(self):
        raw = [
            [1, "Chapter 1", 1, {}],
            [2, "1.1 Intro", 2, {}],
            [2, "1.2 Core", 8, {}],
            [1, "Chapter 2", 15, {}],
        ]
        result = normalize_toc(raw, total_pages=25)
        leaves = collect_all_leaves_ordered(result)
        intro = next(l for l in leaves if l.title == "1.1 Intro")
        # page_end = next_entry.page_start - 1 = 8 - 1 = 7
        assert intro.page_end == 7

    def test_last_entry_gets_total_pages_as_end(self):
        raw = [
            [1, "Chapter 1", 1, {}],
            [2, "1.1 Only Section", 2, {}],
        ]
        result = normalize_toc(raw, total_pages=50)
        leaves = collect_all_leaves_ordered(result)
        assert leaves[-1].page_end == 50

    def test_flat_fallback_page_ends(self):
        raw = [
            [1, "Chapter 1", 1, {}],
            [1, "Chapter 2", 11, {}],
            [1, "Chapter 3", 21, {}],
        ]
        result = normalize_toc(raw, total_pages=30)
        assert result[0].page_end == 10  # 11 - 1
        assert result[1].page_end == 20  # 21 - 1
        assert result[2].page_end == 30  # last entry

    def test_three_level_toc(self):
        raw = [
            [1, "Part I", 1, {}],
            [2, "Chapter 1", 2, {}],
            [3, "1.1 Subsection", 3, {}],
            [3, "1.2 Subsection", 7, {}],
        ]
        result = normalize_toc(raw, total_pages=15)
        leaves = collect_all_leaves_ordered(result)
        leaf_titles = [l.title for l in leaves]
        assert "1.1 Subsection" in leaf_titles
        assert "1.2 Subsection" in leaf_titles
