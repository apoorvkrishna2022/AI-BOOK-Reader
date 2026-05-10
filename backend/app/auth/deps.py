"""FastAPI dependency: get_current_user.

Extracts and validates the JWT from the Authorization header, then
loads the user from the DB. Raises AuthError on any failure.
"""

from __future__ import annotations

from fastapi import Depends, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.auth.jwt import decode_access_token
from app.db.client import get_db
from app.db.repositories.user_repository import UserRepository
from app.errors import AuthError
from app.models.user import User


def get_database(request: Request) -> AsyncIOMotorDatabase:
    return get_db()


async def get_current_user(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> User:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise AuthError("Missing or malformed Authorization header.")
    token = auth_header[len("Bearer "):]

    payload = decode_access_token(token)
    student_id: str = payload.get("sub", "")
    if not student_id:
        raise AuthError("Token is missing subject claim.")

    repo = UserRepository(db)
    user_doc = await repo.find_by_student_id(student_id)
    if user_doc is None:
        raise AuthError("User not found.")

    return User(
        student_id=user_doc["student_id"],
        email=user_doc["email"],
        password_hash=user_doc["password_hash"],
        created_at=user_doc["created_at"],
        updated_at=user_doc["updated_at"],
    )
