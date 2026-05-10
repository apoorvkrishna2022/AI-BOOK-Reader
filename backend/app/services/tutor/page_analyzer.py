"""Three-pass Haiku VLM analysis of a single PDF page image.

Each pass is a separate messages.create call to Claude Haiku with the page
rendered as a base64 PNG. Results are structured for the tutor agent to use.
"""

from __future__ import annotations

import logging

from app.services.ai.client import get_ai_client

logger = logging.getLogger(__name__)

_HAIKU_MODEL = "claude-haiku-4-5-20251001"

_PASS_QUESTIONS = [
    (
        "topology",
        "Describe the structure of this page: list headings, subheadings, "
        "number of paragraphs, whether there are charts/graphs/equations/tables.",
    ),
    (
        "text_content",
        "Extract and summarize the main textual educational content of this page.",
    ),
    (
        "visuals",
        "Describe in detail any charts, graphs, diagrams, equations, or tables on "
        "this page. If none, say 'None'.",
    ),
]


def _vision_message(base64_str: str, question: str) -> list[dict]:
    """Build the messages list for a single vision pass."""
    return [
        {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": base64_str,
                    },
                },
                {"type": "text", "text": question},
            ],
        }
    ]


async def analyze_page(base64_str: str) -> dict[str, str]:
    """Run three focused Haiku passes on the page image.

    Args:
        base64_str: Base64-encoded PNG of the PDF page.

    Returns:
        Dict with keys ``topology``, ``text_content``, ``visuals``.
        If a pass fails, the corresponding field contains an error note.
    """
    client = get_ai_client()
    result: dict[str, str] = {}

    for field_name, question in _PASS_QUESTIONS:
        try:
            response = await client.messages.create(
                model=_HAIKU_MODEL,
                messages=_vision_message(base64_str, question),
                max_tokens=1024,
            )
            text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    text += block.text
            result[field_name] = text.strip()
        except Exception as exc:
            logger.warning(
                "page_analyzer_pass_failed",
                field=field_name,
                error=str(exc),
            )
            result[field_name] = f"[Analysis unavailable: {exc}]"

    return result
