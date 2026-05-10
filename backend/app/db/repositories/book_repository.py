"""Book repository — every query scoped by student_id."""

from __future__ import annotations

from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.db.repositories.base import BaseRepository
from app.errors import ForbiddenError, NotFoundError


class BookRepository(BaseRepository):
    collection_name = "books"

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        super().__init__(db)

    async def create_pending(
        self,
        student_id: str,
        book_id: str,
        raw_filename: str,
        title: str,
        author: str | None = None,
    ) -> dict:
        now = datetime.utcnow()
        doc = {
            "book_id": book_id,
            "student_id": student_id,
            "title": title,
            "author": author,
            "raw_filename": raw_filename,
            "storage_path": "",
            "status": "pending",
            "error_message": None,
            "ingestion_warnings": [],
            "module_count": 0,
            "page_count": 0,
            "book_structure": None,
            "thumbnail_b64": None,
            "structure_extracted_at": None,
            "upload_timestamp": now,
            "ingestion_started_at": None,
            "ingestion_completed_at": None,
            "created_at": now,
            "updated_at": now,
        }
        await self._col.insert_one(doc)
        doc.pop("_id", None)
        return doc

    async def set_storage_path(self, book_id: str, storage_path: str) -> None:
        now = datetime.utcnow()
        await self._col.update_one(
            {"book_id": book_id},
            {"$set": {"storage_path": storage_path, "updated_at": now}},
        )

    async def get_by_id_owned(self, book_id: str, student_id: str) -> dict:
        """Returns the book or raises 403/404 per §9.3."""
        return await self._check_ownership("book_id", book_id, student_id)

    async def get_by_id(self, book_id: str) -> dict | None:
        """Unscoped lookup — for internal use only (e.g., ingestion worker)."""
        return await self._col.find_one({"book_id": book_id})

    async def set_status(
        self,
        book_id: str,
        status: str,
        *,
        error_message: str | None = None,
        module_count: int | None = None,
        ingestion_started_at: datetime | None = None,
        ingestion_completed_at: datetime | None = None,
        ingestion_warnings: list[str] | None = None,
    ) -> None:
        now = datetime.utcnow()
        update: dict = {"status": status, "updated_at": now}
        if error_message is not None:
            update["error_message"] = error_message
        if module_count is not None:
            update["module_count"] = module_count
        if ingestion_started_at is not None:
            update["ingestion_started_at"] = ingestion_started_at
        if ingestion_completed_at is not None:
            update["ingestion_completed_at"] = ingestion_completed_at
        if ingestion_warnings is not None:
            update["ingestion_warnings"] = ingestion_warnings
        await self._col.update_one({"book_id": book_id}, {"$set": update})

    async def list_for_student(self, student_id: str) -> list[dict]:
        cursor = self._col.find(
            {"student_id": student_id},
            sort=[("upload_timestamp", DESCENDING)],
        )
        docs = await cursor.to_list(length=None)
        for d in docs:
            d.pop("_id", None)
        return docs

    async def rename_book(self, book_id: str, student_id: str, new_title: str) -> dict:
        """Set a new title on an owned book. Returns updated projection.

        Raises ForbiddenError/NotFoundError via get_by_id_owned.
        """
        # Ownership check — raises 403/404 if not owned
        await self.get_by_id_owned(book_id, student_id)

        now = datetime.utcnow()
        await self._col.update_one(
            {"book_id": book_id, "student_id": student_id},
            {"$set": {"title": new_title, "updated_at": now}},
        )
        return {"book_id": book_id, "title": new_title}

    async def save_book_structure(
        self, book_id: str, structure_dict: dict
    ) -> None:
        """Persist the book_structure field and record structure_extracted_at."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"book_id": book_id},
            {
                "$set": {
                    "book_structure": structure_dict,
                    "structure_extracted_at": now,
                    "updated_at": now,
                }
            },
        )

    async def get_book_structure(
        self, book_id: str, student_id: str
    ) -> dict | None:
        """Return the book_structure dict for an owned book.

        Returns None if the field is not yet set.
        Raises ForbiddenError/NotFoundError via get_by_id_owned.
        """
        book = await self.get_by_id_owned(book_id, student_id)
        return book.get("book_structure") or None

    async def set_status_extracted(
        self,
        book_id: str,
        title: str,
        author: str | None,
        page_count: int,
    ) -> None:
        """Set status='extracted' and record extraction metadata in one write."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"book_id": book_id},
            {
                "$set": {
                    "status": "extracted",
                    "title": title,
                    "author": author,
                    "page_count": page_count,
                    "structure_extracted_at": now,
                    "updated_at": now,
                }
            },
        )

    async def save_thumbnail_b64(self, book_id: str, thumbnail_b64: str) -> None:
        """Store base64-encoded PNG thumbnail on the book document."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"book_id": book_id},
            {"$set": {"thumbnail_b64": thumbnail_b64, "updated_at": now}},
        )

    async def delete_book(self, book_id: str, student_id: str) -> str:
        """Verify ownership then delete the book document.

        Returns the storage_path so the caller can clean up the file.
        Raises ForbiddenError/NotFoundError via get_by_id_owned.
        """
        doc = await self.get_by_id_owned(book_id, student_id)
        storage_path: str = doc.get("storage_path", "")
        await self._col.delete_one({"book_id": book_id, "student_id": student_id})
        return storage_path
