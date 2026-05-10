"""Anthropic SDK wrapper with retry + timeout.

All AI calls in the application must go through this module.
Never import anthropic SDK directly from route handlers.
"""

from __future__ import annotations

import asyncio
import logging

import anthropic
from anthropic import APIConnectionError, APIStatusError, AsyncAnthropic

from app.config import settings
from app.errors import AiUpstreamError

logger = logging.getLogger(__name__)

_client: AsyncAnthropic | None = None


def get_ai_client() -> AsyncAnthropic:
    global _client  # noqa: PLW0603
    if _client is None:
        _client = AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            timeout=settings.AI_REQUEST_TIMEOUT_SECONDS,
        )
    return _client


# Exponential backoff delays (seconds): attempt 0→2s, 1→8s, 2→32s
_BACKOFF = [2, 8, 32]


async def complete(
    model: str,
    system: str,
    messages: list[dict],
    max_tokens: int,
) -> str:
    """Call the Anthropic Messages API with retry + exponential backoff.

    Returns the text content of the first message block.
    Raises AiUpstreamError after all retries are exhausted.
    """
    client = get_ai_client()
    last_exc: Exception | None = None

    for attempt in range(settings.AI_MAX_RETRIES):
        try:
            response = await client.messages.create(
                model=model,
                system=system,
                messages=messages,
                max_tokens=max_tokens,
            )
            # Extract text from the first content block
            for block in response.content:
                if hasattr(block, "text"):
                    return block.text
            raise AiUpstreamError("AI returned an empty response.")

        except APIStatusError as exc:
            if exc.status_code >= 500:
                last_exc = exc
                logger.warning(
                    "ai_upstream_5xx",
                    status=exc.status_code,
                    attempt=attempt,
                    model=model,
                )
                if attempt < settings.AI_MAX_RETRIES - 1:
                    await asyncio.sleep(_BACKOFF[min(attempt, len(_BACKOFF) - 1)])
                continue
            # 4xx errors are not retried
            raise AiUpstreamError(
                f"AI API error {exc.status_code}: {exc.message}"
            ) from exc

        except APIConnectionError as exc:
            last_exc = exc
            logger.warning("ai_connection_error", attempt=attempt, error=str(exc))
            if attempt < settings.AI_MAX_RETRIES - 1:
                await asyncio.sleep(_BACKOFF[min(attempt, len(_BACKOFF) - 1)])
            continue

        except asyncio.TimeoutError as exc:
            last_exc = exc
            logger.warning("ai_timeout", attempt=attempt)
            if attempt < settings.AI_MAX_RETRIES - 1:
                await asyncio.sleep(_BACKOFF[min(attempt, len(_BACKOFF) - 1)])
            continue

    raise AiUpstreamError(
        f"AI service unavailable after {settings.AI_MAX_RETRIES} attempts: {last_exc}"
    ) from last_exc


async def count_tokens(model: str, system: str, messages: list[dict]) -> int:
    """Authoritative token count via the Anthropic API.

    Only called when the offline estimate is within 5K of the warning threshold.
    """
    client = get_ai_client()
    try:
        response = await client.messages.count_tokens(
            model=model,
            system=system,
            messages=messages,  # type: ignore[arg-type]
        )
        return response.input_tokens
    except Exception as exc:
        logger.warning("token_count_api_failed", error=str(exc))
        return 0
