"""Create all MongoDB indexes on application startup."""

from __future__ import annotations

import structlog
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel

logger = structlog.get_logger(__name__)


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Idempotently create all required indexes.

    Safe to call on every startup — MongoDB ignores duplicate index creation.
    """
    await _ensure_users_indexes(db)
    await _ensure_books_indexes(db)
    await _ensure_modules_indexes(db)
    logger.info("indexes_ensured")


async def _ensure_users_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.users.create_indexes([
        IndexModel([("email", ASCENDING)], unique=True, name="email_unique"),
        IndexModel([("student_id", ASCENDING)], unique=True, name="student_id_unique"),
    ])


async def _ensure_books_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.books.create_indexes([
        IndexModel([("book_id", ASCENDING)], unique=True, name="book_id_unique"),
        IndexModel(
            [("student_id", ASCENDING), ("upload_timestamp", DESCENDING)],
            name="student_books_list",
        ),
        IndexModel(
            [("student_id", ASCENDING), ("book_id", ASCENDING)],
            name="student_book_ownership",
        ),
        IndexModel(
            [("status", ASCENDING), ("ingestion_started_at", ASCENDING)],
            name="ingestion_status_diagnostic",
        ),
    ])


async def _ensure_modules_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.modules.create_indexes([
        IndexModel([("module_id", ASCENDING)], unique=True, name="module_id_unique"),
        IndexModel(
            [("student_id", ASCENDING), ("module_id", ASCENDING)],
            name="student_module_ownership",
        ),
        IndexModel(
            [("book_id", ASCENDING), ("chapter_index", ASCENDING), ("sequence", ASCENDING)],
            name="module_tree_traversal",
        ),
        IndexModel(
            [
                ("student_id", ASCENDING),
                ("book_id", ASCENDING),
                ("chapter_index", ASCENDING),
                ("sequence", ASCENDING),
            ],
            name="l2_assembly_query",
        ),
        IndexModel([("last_message_at", DESCENDING)], name="last_message_diagnostic"),
    ])
