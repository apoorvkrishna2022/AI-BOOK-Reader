"""Authentication endpoints: POST /auth/register, POST /auth/login."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.auth.jwt import create_access_token
from app.auth.passwords import hash_password, verify_password
from app.db.client import get_db
from app.db.repositories.user_repository import UserRepository
from app.errors import AuthError, ConflictError, ValidationError
from app.models.api import ApiResponse, LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["auth"])


def _get_db(request: Request) -> AsyncIOMotorDatabase:
    return get_db()


@router.post("/register", status_code=201)
async def register(
    body: RegisterRequest,
    db: AsyncIOMotorDatabase = Depends(_get_db),
) -> ApiResponse:
    if "@" not in body.email or len(body.email) < 5:
        raise ValidationError("Invalid email address.")

    repo = UserRepository(db)
    if await repo.email_exists(body.email):
        raise ConflictError("An account with that email already exists.")

    student_id = str(uuid.uuid4())
    password_hash = hash_password(body.password)
    user = await repo.create(
        student_id=student_id,
        email=body.email,
        password_hash=password_hash,
    )

    return ApiResponse.ok({"student_id": user["student_id"], "email": user["email"]})


@router.post("/login", status_code=200)
async def login(
    body: LoginRequest,
    db: AsyncIOMotorDatabase = Depends(_get_db),
) -> ApiResponse:
    repo = UserRepository(db)
    user_doc = await repo.find_by_email(body.email)

    if user_doc is None or not verify_password(body.password, user_doc["password_hash"]):
        raise AuthError("Invalid email or password.")

    token = create_access_token(
        student_id=user_doc["student_id"],
        email=user_doc["email"],
    )

    from app.config import settings
    return ApiResponse.ok({
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.JWT_ACCESS_TOKEN_TTL_SECONDS,
    })
