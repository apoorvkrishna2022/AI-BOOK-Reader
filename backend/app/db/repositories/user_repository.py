"""User repository — no student_id scoping (users own themselves)."""

from __future__ import annotations

from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.user import User


class UserRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._db = db
        self._col = db.users

    async def find_by_email(self, email: str) -> dict | None:
        return await self._col.find_one({"email": email.lower()})

    async def find_by_student_id(self, student_id: str) -> dict | None:
        return await self._col.find_one({"student_id": student_id})

    async def create(
        self, student_id: str, email: str, password_hash: str
    ) -> dict:
        now = datetime.utcnow()
        doc = {
            "student_id": student_id,
            "email": email.lower(),
            "password_hash": password_hash,
            "created_at": now,
            "updated_at": now,
        }
        await self._col.insert_one(doc)
        # Return without the internal _id
        doc.pop("_id", None)
        return doc

    async def email_exists(self, email: str) -> bool:
        doc = await self._col.find_one({"email": email.lower()}, projection={"_id": 1})
        return doc is not None
