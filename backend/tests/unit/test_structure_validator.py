"""Unit tests for the pure structure validation function."""

from __future__ import annotations

import pytest

from app.models.structure import BookStructureIn, StructureChapterIn, StructureSectionIn
from app.services.structure_validator import validate_structure


def _make_section(title: str, page_start: int, page_end: int) -> StructureSectionIn:
    return StructureSectionIn(title=title, page_start=page_start, page_end=page_end)


def _make_chapter(name: str, sections: list[StructureSectionIn]) -> StructureChapterIn:
    return StructureChapterIn(name=name, sections=sections)


def _make_structure(chapters: list[StructureChapterIn]) -> BookStructureIn:
    return BookStructureIn(chapters=chapters)


# ---- Happy path ----


@pytest.mark.unit
def test_valid_single_chapter_single_section():
    """A minimal valid structure (1 chapter, 1 section) produces no errors."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [_make_section("Intro", 1, 10)])
    ])
    errors = validate_structure(structure, total_pages=100)
    assert errors == []


@pytest.mark.unit
def test_valid_multi_chapter():
    """Multiple non-overlapping chapters produce no errors."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [
            _make_section("Sec 1.1", 1, 15),
            _make_section("Sec 1.2", 16, 30),
        ]),
        _make_chapter("Chapter 2", [
            _make_section("Sec 2.1", 31, 50),
        ]),
    ])
    errors = validate_structure(structure, total_pages=50)
    assert errors == []


@pytest.mark.unit
def test_valid_section_at_last_page():
    """A section whose page_end equals total_pages is valid."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [_make_section("Last Section", 90, 100)])
    ])
    errors = validate_structure(structure, total_pages=100)
    assert errors == []


# ---- page_end > total_pages ----


@pytest.mark.unit
def test_section_page_end_exceeds_total_pages():
    """A section with page_end > total_pages produces an error."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [_make_section("Too Long", 1, 101)])
    ])
    errors = validate_structure(structure, total_pages=100)
    assert len(errors) == 1
    assert "page_end" in errors[0]
    assert "101" in errors[0]
    assert "100" in errors[0]


# ---- Overlap detection ----


@pytest.mark.unit
def test_overlapping_sections_in_same_chapter():
    """Sections that overlap within a chapter produce an overlap error."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [
            _make_section("Sec A", 1, 20),
            _make_section("Sec B", 15, 30),  # overlaps with Sec A
        ])
    ])
    errors = validate_structure(structure, total_pages=100)
    assert any("overlap" in e.lower() for e in errors)


@pytest.mark.unit
def test_sections_not_sorted_by_page_start():
    """Sections not sorted by page_start produce an ordering error."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [
            _make_section("Sec B", 30, 50),
            _make_section("Sec A", 10, 20),  # earlier page_start comes second
        ])
    ])
    errors = validate_structure(structure, total_pages=100)
    assert any("sorted" in e.lower() for e in errors)


# ---- Error message specificity ----


@pytest.mark.unit
def test_error_message_names_the_chapter_and_section():
    """Error messages include the chapter name and section title."""
    structure = _make_structure([
        _make_chapter("Methods", [_make_section("Step 1", 1, 200)])
    ])
    errors = validate_structure(structure, total_pages=100)
    assert len(errors) == 1
    assert "Methods" in errors[0]
    assert "Step 1" in errors[0]


@pytest.mark.unit
def test_multiple_sections_with_multiple_errors():
    """All errors are reported, not just the first one."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [
            _make_section("Sec A", 1, 200),   # page_end > total_pages
            _make_section("Sec B", 5, 300),   # page_end > total_pages, also unsorted
        ])
    ])
    errors = validate_structure(structure, total_pages=100)
    # At minimum the two page_end violations should appear
    assert len(errors) >= 2


@pytest.mark.unit
def test_no_errors_for_adjacent_non_overlapping_sections():
    """Sections where section[i].page_end == section[i+1].page_start - 1 are valid."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [
            _make_section("Part 1", 1, 10),
            _make_section("Part 2", 11, 20),
        ])
    ])
    errors = validate_structure(structure, total_pages=20)
    assert errors == []


@pytest.mark.unit
def test_sections_sharing_a_boundary_page_overlap_error():
    """page_end == next page_start means they share a page → overlap error."""
    structure = _make_structure([
        _make_chapter("Chapter 1", [
            _make_section("Part 1", 1, 10),
            _make_section("Part 2", 10, 20),  # page_end(10) >= page_start(10): overlap
        ])
    ])
    errors = validate_structure(structure, total_pages=20)
    assert any("overlap" in e.lower() for e in errors)
