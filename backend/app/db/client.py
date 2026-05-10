"""Motor async MongoDB client — lifecycle managed via FastAPI lifespan."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import settings

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def get_client() -> AsyncIOMotorClient:
    if _client is None:
        raise RuntimeError("MongoDB client has not been initialised. Call connect() first.")
    return _client


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("MongoDB database has not been initialised. Call connect() first.")
    return _db


async def connect() -> None:
    """Open the Motor connection pool. Called on FastAPI startup."""
    global _client, _db  # noqa: PLW0603
    _client = AsyncIOMotorClient(
        settings.MONGO_URI,
        serverSelectionTimeoutMS=5000,
    )
    _db = _client[settings.MONGO_DB_NAME]
    # Ping to confirm connectivity
    await _client.admin.command("ping")


async def disconnect() -> None:
    """Close the connection pool. Called on FastAPI shutdown."""
    global _client, _db  # noqa: PLW0603
    if _client is not None:
        _client.close()
        _client = None
        _db = None
