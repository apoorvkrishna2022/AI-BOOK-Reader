"""TOC extraction and normalisation per ARCHITECTURE.md §7.4."""

from __future__ import annotations

import fitz

from app.errors import NoTocError
from app.services.ingestion.state import IngestionState, TocEntry


def extract_toc(state: IngestionState) -> IngestionState:
    """Node 2 — extract and normalise TOC entries."""
    raw_toc = state.doc.get_toc(simple=False)
    entries = normalize_toc(raw_toc, total_pages=state.page_count)
    if not entries:
        raise NoTocError("TOC entries collapsed to zero after normalization.")
    return state.with_(toc_entries=entries)


def normalize_toc(raw_toc: list, total_pages: int) -> list[TocEntry]:
    """Convert raw PyMuPDF TOC list to normalised TocEntry objects.

    PyMuPDF raw format: [[level, title, page, dest], ...]
    - Computes page_end for each entry.
    - Identifies leaf sections.
    - Handles flat TOC fallback (all level == 1).
    - If leaves collapse to zero, synthesises per-level-1-entry modules.
    """
    if not raw_toc:
        return []

    # Build a flat list with page info
    items = []
    for raw in raw_toc:
        level = raw[0]
        title = (raw[1] or "").strip()
        page = int(raw[2])
        if page < 1:
            page = 1
        items.append({"level": level, "title": title, "page_start": page})

    # Compute page_end for each item
    for i, item in enumerate(items):
        if i < len(items) - 1:
            next_page = items[i + 1]["page_start"]
            item["page_end"] = max(item["page_start"], next_page - 1)
        else:
            item["page_end"] = total_pages

    # Check for flat TOC (all level == 1) — flat-fallback per §7.4
    levels = {it["level"] for it in items}
    is_flat = levels == {1}

    if is_flat:
        return _build_flat_fallback(items)

    return _build_hierarchical(items, total_pages)


def _build_flat_fallback(items: list[dict]) -> list[TocEntry]:
    """Each level-1 entry becomes a chapter with exactly one module (same title)."""
    entries: list[TocEntry] = []
    for item in items:
        entry = TocEntry(
            level=1,
            title=item["title"],
            page_start=item["page_start"],
            page_end=item["page_end"],
            is_leaf=True,
        )
        entries.append(entry)
    return entries


def _build_hierarchical(items: list[dict], total_pages: int) -> list[TocEntry]:
    """Build a tree from multi-level TOC and identify leaf nodes."""
    root_children: list[TocEntry] = []
    stack: list[TocEntry] = []

    for item in items:
        entry = TocEntry(
            level=item["level"],
            title=item["title"],
            page_start=item["page_start"],
            page_end=item["page_end"],
        )

        # Pop stack until we find a parent at a lower level
        while stack and stack[-1].level >= entry.level:
            stack.pop()

        if stack:
            stack[-1].children.append(entry)
        else:
            root_children.append(entry)

        stack.append(entry)

    # Mark leaf nodes
    _mark_leaves(root_children)

    # Synthesise if no leaves were found
    leaves = _collect_leaves(root_children)
    if not leaves:
        # Fallback: treat every level-1 entry as a module
        for entry in root_children:
            entry.is_leaf = True

    return root_children


def _mark_leaves(entries: list[TocEntry]) -> None:
    for entry in entries:
        if not entry.children:
            entry.is_leaf = True
        else:
            _mark_leaves(entry.children)


def _collect_leaves(entries: list[TocEntry]) -> list[TocEntry]:
    leaves: list[TocEntry] = []
    for entry in entries:
        if entry.is_leaf:
            leaves.append(entry)
        else:
            leaves.extend(_collect_leaves(entry.children))
    return leaves


def get_chapter_for_leaf(entry: TocEntry, root_entries: list[TocEntry]) -> tuple[str, int]:
    """Return (chapter_title, chapter_index) for a leaf entry.

    Walks the tree to find the level-1 ancestor.
    Returns ("Unknown Chapter", 1) if not found.
    """
    for idx, chapter in enumerate(root_entries, start=1):
        if _entry_is_descendant(chapter, entry):
            return chapter.title, idx
    return "Unknown Chapter", 1


def _entry_is_descendant(ancestor: TocEntry, target: TocEntry) -> bool:
    if ancestor is target:
        return True
    return any(_entry_is_descendant(child, target) for child in ancestor.children)


def collect_all_leaves_ordered(root_entries: list[TocEntry]) -> list[TocEntry]:
    """Return all leaf entries in document order."""
    return _collect_leaves(root_entries)
