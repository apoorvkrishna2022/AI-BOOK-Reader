"""Anthropic tool schemas for the Socratic tutor agent."""

from __future__ import annotations

READ_PAGE_TOOL: dict = {
    "name": "read_page",
    "description": (
        "Read and analyze a specific page from the textbook PDF. "
        "Call this when you need to understand the content of a page before teaching it."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "page_num": {
                "type": "integer",
                "description": "The 1-indexed page number to read.",
            }
        },
        "required": ["page_num"],
    },
}

ADVANCE_PAGE_TOOL: dict = {
    "name": "advance_page",
    "description": (
        "Advance the tutoring session to a new page. "
        "Call this ONLY when the student has confirmed they understood the current page "
        "and are ready to move on."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "page_num": {
                "type": "integer",
                "description": "The page number to advance to.",
            }
        },
        "required": ["page_num"],
    },
}

TUTOR_TOOLS: list[dict] = [READ_PAGE_TOOL, ADVANCE_PAGE_TOOL]
