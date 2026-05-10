"""Two-tier token estimator per ARCHITECTURE.md §6.6.

Tier 1 (cheap offline): max(1, ceil(len(text) / 3.5))
Tier 2 (authoritative): call Anthropic count_tokens API — only when
the offline estimate is within 5K of CONTEXT_TOKEN_WARN_THRESHOLD.
"""

from __future__ import annotations

import math

from app.config import settings


def estimate_tokens_offline(text: str) -> int:
    """Fast character-based estimator. Empirically within 12% for English."""
    return max(1, math.ceil(len(text) / 3.5))


async def estimate_tokens(text: str) -> int:
    """Offline estimate only (returns the offline figure).

    Use `get_authoritative_count` when you need accuracy near budget limits.
    """
    return estimate_tokens_offline(text)


async def get_authoritative_count(
    model: str,
    system: str,
    messages: list[dict],
) -> int:
    """Return accurate token count from Anthropic API.

    Falls back to offline estimate if the API call fails.
    """
    from app.services.ai import client as ai_client

    total_offline = estimate_tokens_offline(system) + sum(
        estimate_tokens_offline(m.get("content", "")) for m in messages
    )

    # Only call the API if we're within 5K of the warning threshold
    near_threshold = (
        total_offline > settings.CONTEXT_TOKEN_WARN_THRESHOLD - 5000
    )
    if not near_threshold:
        return total_offline

    count = await ai_client.count_tokens(model=model, system=system, messages=messages)
    return count if count > 0 else total_offline
