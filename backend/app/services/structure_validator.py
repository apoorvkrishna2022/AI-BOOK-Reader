"""Pure validation for a user-submitted BookStructureIn.

No database access — easy to unit-test in isolation.
"""

from __future__ import annotations

from app.models.structure import BookStructureIn, StructureChapterIn, StructureSectionIn


def validate_structure(structure: BookStructureIn, total_pages: int) -> list[str]:
    """Validate a submitted book structure against the document's page count.

    Returns a list of human-readable error messages.
    An empty list means the structure is valid.

    Rules enforced:
    - At least one chapter (Pydantic already enforces min_length=1, but checked
      defensively so callers get a runtime error message if bypassed).
    - Each chapter has at least one section (also Pydantic-enforced, but
      checked defensively).
    - Section titles are non-empty after strip (Pydantic-enforced; checked
      defensively).
    - page_start >= 1 (Pydantic-enforced; checked defensively).
    - page_end <= total_pages.
    - page_start <= page_end (Pydantic-enforced; checked defensively).
    - Within each chapter, sections must be ordered by page_start (ascending).
    - Within each chapter, sections must not overlap:
      section[i].page_end < section[i+1].page_start.
    """
    errors: list[str] = []

    if not structure.chapters:
        errors.append("Structure must contain at least one chapter.")
        return errors

    for ch_idx, chapter in enumerate(structure.chapters, start=1):
        ch_label = f"Chapter {ch_idx} {_quote(chapter.name)}"

        if not chapter.sections:
            errors.append(f"{ch_label}: must contain at least one section.")
            continue

        for sec_idx, section in enumerate(chapter.sections, start=1):
            sec_label = f"{ch_label}: section {_quote(section.title)}"

            # Defensive: non-empty title
            if not section.title.strip():
                errors.append(f"{sec_label}: title must not be blank.")

            # Defensive: page_start >= 1
            if section.page_start < 1:
                errors.append(
                    f"{sec_label}: page_start ({section.page_start}) must be >= 1."
                )

            # page_end within document
            if section.page_end > total_pages:
                errors.append(
                    f"{sec_label}: page_end ({section.page_end}) exceeds document "
                    f"page count ({total_pages})."
                )

            # Defensive: page_start <= page_end
            if section.page_start > section.page_end:
                errors.append(
                    f"{sec_label}: page_start ({section.page_start}) > "
                    f"page_end ({section.page_end})."
                )

        # Check ordering and non-overlap within the chapter
        _check_chapter_ordering(chapter, ch_label, errors)

    return errors


def _check_chapter_ordering(
    chapter: StructureChapterIn,
    ch_label: str,
    errors: list[str],
) -> None:
    """Append ordering/overlap errors for sections within a single chapter."""
    sections = chapter.sections
    for i in range(len(sections) - 1):
        curr = sections[i]
        nxt = sections[i + 1]

        if curr.page_start > nxt.page_start:
            errors.append(
                f"{ch_label}: section {_quote(curr.title)} (page_start={curr.page_start}) "
                f"must come before section {_quote(nxt.title)} "
                f"(page_start={nxt.page_start}). Sections must be sorted by page_start."
            )

        if curr.page_end >= nxt.page_start:
            errors.append(
                f"{ch_label}: section {_quote(curr.title)} ends on page {curr.page_end} "
                f"but section {_quote(nxt.title)} starts on page {nxt.page_start}. "
                f"Sections must not overlap (page_end must be < next page_start)."
            )


def _quote(text: str) -> str:
    """Wrap text in single quotes for readable error messages."""
    return f"'{text}'"
