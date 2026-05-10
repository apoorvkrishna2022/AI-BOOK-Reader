"""Request-level auth middleware.

Decodes the JWT on every protected request and attaches the user to
request.state.user. Routes that need the user call get_current_user()
dependency (which reads from request.state).
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.auth.jwt import decode_access_token
from app.db.client import get_db
from app.db.repositories.user_repository import UserRepository
from app.errors import AuthError
from app.models.user import User

# Paths that do not require a JWT.
_SKIP_PATHS = {
    "/auth/login",
    "/auth/register",
    "/health",
    "/docs",
    "/openapi.json",
    "/redoc",
}


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        # Allow OPTIONS (CORS preflight) through
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path
        if any(path == skip or path.startswith(skip) for skip in _SKIP_PATHS):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return _auth_error_response("Missing or malformed Authorization header.")

        token = auth_header[len("Bearer "):]
        try:
            payload = decode_access_token(token)
        except AuthError as exc:
            return _auth_error_response(exc.message)

        student_id = payload.get("sub", "")
        if not student_id:
            return _auth_error_response("Token is missing subject claim.")

        try:
            db = get_db()
            repo = UserRepository(db)
            user_doc = await repo.find_by_student_id(student_id)
        except Exception:
            return _auth_error_response("Could not load user from database.")

        if user_doc is None:
            return _auth_error_response("User not found.")

        request.state.user = User(
            student_id=user_doc["student_id"],
            email=user_doc["email"],
            password_hash=user_doc["password_hash"],
            created_at=user_doc["created_at"],
            updated_at=user_doc["updated_at"],
        )
        return await call_next(request)


def _auth_error_response(message: str) -> Response:
    import json
    body = {
        "success": False,
        "data": None,
        "error": {"code": "UNAUTHENTICATED", "message": message, "details": None},
    }
    return Response(
        content=json.dumps(body),
        status_code=401,
        media_type="application/json",
    )
