"""L3 conversation history capping.

Implements cap_conversation_pairs() exactly as pseudocoded in ARCHITECTURE.md §6.5.
"""

from __future__ import annotations

from app.models.module import ConversationTurn


def cap_conversation_pairs(
    history: list[ConversationTurn],
    *,
    max_pairs: int,
) -> list[ConversationTurn]:
    """Keep the newest `max_pairs` complete (user, assistant) pairs.

    Rules per §6.5:
    - Walk backwards collecting pairs.
    - Any trailing unpaired user turn at the very end is preserved.
    - The very first turn in the original history is re-prepended if it is
      a synthetic opening or recap turn — even when it was capped out —
      so the AI always sees the framing it produced.
    """
    if not history:
        return []

    # Collect a trailing user turn if the last message was user (no pairing yet).
    trailing: list[ConversationTurn] = []
    i = len(history) - 1
    if history[i].role == "user":
        trailing.insert(0, history[i])
        i -= 1

    # Walk backwards collecting complete (user, assistant) pairs.
    pairs: list[tuple[ConversationTurn, ConversationTurn]] = []
    while i >= 1 and len(pairs) < max_pairs:
        if history[i].role == "assistant" and history[i - 1].role == "user":
            pairs.insert(0, (history[i - 1], history[i]))
            i -= 2
        else:
            i -= 1  # skip stray turns

    flat: list[ConversationTurn] = []

    # Preserve the very first synthetic opening or recap turn, even when capped.
    first = history[0]
    if first.is_synthetic_opening or first.is_recap:
        # Only re-add if it is NOT already the first turn in `pairs`.
        already_included = pairs and pairs[0][0] is first
        if not already_included:
            flat.append(first)

    for user_turn, assistant_turn in pairs:
        flat.extend([user_turn, assistant_turn])

    flat.extend(trailing)
    return flat
