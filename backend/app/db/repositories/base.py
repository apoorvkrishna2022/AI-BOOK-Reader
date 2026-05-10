"""Base repository — enforces student_id on every query.

All repositories must inherit from BaseRepository and call super() variants.
Routes must NEVER call raw Mongo queries — always go through a repository.
"""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorDatabase

from app.errors import ForbiddenError, NotFoundError


class BaseRepository:
    """Provides auth-scoped CRUD helpers.

    Subclasses declare `collection_name` and delegate to these methods to
    guarantee that `student_id` is always part of the query filter.
    """

    collection_name: str  # must be set by subclass

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._db = db
        self._col: AsyncIOMotorCollection = db[self.collection_name]

    # ---- Internal helpers ----

    def _owned_filter(self, student_id: str, extra: dict | None = None) -> dict:
        """Build a filter that includes student_id."""
        f: dict = {"student_id": student_id}
        if extra:
            f.update(extra)
        return f

    async def _check_ownership(self, id_field: str, id_value: str, student_id: str) -> dict:
        """Raise 403/404 depending on whether the document exists vs is wrong-owner.

        Per §9.3: check existence WITHOUT student_id first, then check ownership.
        """
        doc = await self._col.find_one({id_field: id_value})
        if doc is None:
            raise NotFoundError(f"Resource with {id_field}={id_value!r} not found.")
        if doc.get("student_id") != student_id:
            raise ForbiddenError()
        return doc

    # ---- Scoped CRUD ----

    async def find_one(
        self, student_id: str, extra_filter: dict | None = None, projection: dict | None = None
    ) -> dict | None:
        f = self._owned_filter(student_id, extra_filter)
        return await self._col.find_one(f, projection=projection)

    async def find_many(
        self,
        student_id: str,
        extra_filter: dict | None = None,
        sort: list | None = None,
        projection: dict | None = None,
    ) -> list[dict]:
        f = self._owned_filter(student_id, extra_filter)
        cursor = self._col.find(f, projection=projection)
        if sort:
            cursor = cursor.sort(sort)
        return await cursor.to_list(length=None)

    async def update_one(
        self,
        student_id: str,
        extra_filter: dict,
        update: dict,
    ) -> bool:
        f = self._owned_filter(student_id, extra_filter)
        result = await self._col.update_one(f, update)
        return result.modified_count > 0

    async def insert_one(self, document: dict) -> str:
        result = await self._col.insert_one(document)
        return str(result.inserted_id)
