"""Rate limiting middleware — no-op implementation for v1.

The middleware slot is wired in so v1.1 can replace the body without
changing main.py.
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """No-op rate limiter for v1. Real implementation in v1.1."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        return await call_next(request)
