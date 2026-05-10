"""Shared pytest fixtures for all tests."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient

from app.auth.jwt import create_access_token
from app.auth.passwords import hash_password
from app.config import settings


@pytest_asyncio.fixture
async def mock_db():
    """In-memory MongoDB mock using mongomock-motor."""
    client = AsyncMongoMockClient()
    db = client[settings.MONGO_DB_NAME]
    return db


@pytest_asyncio.fixture
async def app_with_mock_db(mock_db):
    """FastAPI app with DB replaced by mongomock, startup bypassed."""
    # Patch the DB module BEFORE importing main
    import app.db.client as db_module
    db_module._db = mock_db  # type: ignore[attr-defined]
    db_module._client = AsyncMongoMockClient()  # type: ignore[attr-defined]

    from app.main import create_app

    application = create_app()

    # Override lifespan to avoid real MongoDB connection
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def mock_lifespan(app):
        import app.db.client as db_client
        db_client._db = mock_db
        db_client._client = AsyncMongoMockClient()
        yield

    application.router.lifespan_context = mock_lifespan

    yield application


@pytest_asyncio.fixture
async def client(app_with_mock_db) -> AsyncGenerator[AsyncClient, None]:
    """httpx AsyncClient for integration tests."""
    async with AsyncClient(
        transport=ASGITransport(app=app_with_mock_db),
        base_url="http://testserver",
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def test_user(mock_db) -> dict:
    """Create a test user in the mock DB and return user info + token."""
    student_id = str(uuid.uuid4())
    email = f"test_{student_id[:8]}@example.com"
    password = "testpassword123"
    now = datetime.utcnow()

    await mock_db.users.insert_one({
        "student_id": student_id,
        "email": email,
        "password_hash": hash_password(password),
        "created_at": now,
        "updated_at": now,
    })

    token = create_access_token(student_id=student_id, email=email)
    return {
        "student_id": student_id,
        "email": email,
        "password": password,
        "token": token,
    }


@pytest_asyncio.fixture
async def test_user_b(mock_db) -> dict:
    """A second test user for isolation tests."""
    student_id = str(uuid.uuid4())
    email = f"testb_{student_id[:8]}@example.com"
    password = "testpassword456"
    now = datetime.utcnow()

    await mock_db.users.insert_one({
        "student_id": student_id,
        "email": email,
        "password_hash": hash_password(password),
        "created_at": now,
        "updated_at": now,
    })

    token = create_access_token(student_id=student_id, email=email)
    return {
        "student_id": student_id,
        "email": email,
        "token": token,
    }


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
