"""Module repository — every query scoped by student_id."""

from __future__ import annotations

from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING

from app.db.repositories.base import BaseRepository
from app.models.module import ConversationTurn


class ModuleRepository(BaseRepository):
    collection_name = "modules"

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        super().__init__(db)

    async def get_by_id_owned(self, module_id: str, student_id: str) -> dict:
        """Returns the module or raises 403/404 per §9.3."""
        return await self._check_ownership("module_id", module_id, student_id)

    async def get_by_id(self, module_id: str) -> dict | None:
        """Unscoped — for internal use only."""
        return await self._col.find_one({"module_id": module_id})

    async def create(self, doc: dict) -> None:
        await self._col.insert_one(doc)

    async def insert_many(self, docs: list[dict]) -> None:
        if docs:
            await self._col.insert_many(docs)

    async def get_modules_for_book(self, book_id: str, student_id: str) -> list[dict]:
        """Return all modules for a book ordered by (chapter_index, sequence)."""
        cursor = self._col.find(
            {"book_id": book_id, "student_id": student_id},
            sort=[("chapter_index", ASCENDING), ("sequence", ASCENDING)],
        )
        docs = await cursor.to_list(length=None)
        for d in docs:
            d.pop("_id", None)
        return docs

    async def append_conversation_turns(
        self,
        module_id: str,
        student_turn: ConversationTurn,
        assistant_turn: ConversationTurn,
    ) -> None:
        """Atomically append both turns with a single $push $each (US-06 AC bullet 3)."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"module_id": module_id},
            {
                "$push": {
                    "conversation_history": {
                        "$each": [
                            student_turn.model_dump(),
                            assistant_turn.model_dump(),
                        ]
                    }
                },
                "$set": {
                    "last_message_at": assistant_turn.timestamp,
                    "updated_at": now,
                },
            },
        )

    async def append_single_turn(self, module_id: str, turn: ConversationTurn) -> None:
        """Append a single turn (used for synthetic opener and recap)."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"module_id": module_id},
            {
                "$push": {"conversation_history": turn.model_dump()},
                "$set": {"last_message_at": turn.timestamp, "updated_at": now},
            },
        )

    async def update_current_page(self, module_id: str, page_num: int) -> None:
        """Persist the tutor's current page position."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"module_id": module_id},
            {"$set": {"current_page": page_num, "updated_at": now}},
        )

    async def set_notes_generation_status(
        self, module_id: str, status: str, started_at: datetime | None = None
    ) -> None:
        now = datetime.utcnow()
        update: dict = {"notes_generation_status": status, "updated_at": now}
        if started_at is not None:
            update["notes_generation_started_at"] = started_at
        await self._col.update_one({"module_id": module_id}, {"$set": update})

    async def write_ai_notes(
        self,
        module_id: str,
        ai_notes: dict,
        preserve_student_edits: bool = True,
    ) -> None:
        """Write ai_generated sub-field; preserves student_edits unless first time.

        Uses $unset + $set to handle the case where notes is stored as null
        (MongoDB rejects dot-notation writes into a null parent field).
        """
        now = datetime.utcnow()
        student_edits = None
        if not preserve_student_edits:
            student_edits = {"summary": None, "annotations": [], "updated_at": None}
        else:
            # Fetch existing student_edits to preserve them
            doc = await self._col.find_one(
                {"module_id": module_id}, {"notes.student_edits": 1}
            )
            if doc:
                existing_notes = doc.get("notes") or {}
                student_edits = existing_notes.get("student_edits") or {
                    "summary": None,
                    "annotations": [],
                    "updated_at": None,
                }

        await self._col.update_one(
            {"module_id": module_id},
            {
                "$set": {
                    "notes": {
                        "ai_generated": ai_notes,
                        "student_edits": student_edits,
                    },
                    "notes_generation_status": "completed",
                    "updated_at": now,
                }
            },
        )

    async def write_student_edits(
        self,
        module_id: str,
        summary: str | None,
        annotations: list[str],
    ) -> dict | None:
        """Write student_edits sub-field only. Returns updated module doc."""
        now = datetime.utcnow()
        await self._col.update_one(
            {"module_id": module_id},
            {
                "$set": {
                    "notes.student_edits.summary": summary,
                    "notes.student_edits.annotations": annotations,
                    "notes.student_edits.updated_at": now,
                    "updated_at": now,
                }
            },
        )
        return await self._col.find_one(
            {"module_id": module_id}, projection={"_id": 0}
        )

    async def get_prior_modules_with_notes(
        self,
        student_id: str,
        book_id: str,
        current_chapter_index: int,
        current_sequence: int,
    ) -> list[dict]:
        """Return all prior modules (in order) that have ai_generated notes."""
        cursor = self._col.find(
            {
                "student_id": student_id,
                "book_id": book_id,
                "$or": [
                    {"chapter_index": {"$lt": current_chapter_index}},
                    {
                        "chapter_index": current_chapter_index,
                        "sequence": {"$lt": current_sequence},
                    },
                ],
                "notes.ai_generated": {"$ne": None},
            },
            projection={
                "module_id": 1,
                "title": 1,
                "chapter": 1,
                "notes.ai_generated.summary": 1,
                "notes.ai_generated.notable_questions": 1,
                "notes_generation_status": 1,
            },
            sort=[("chapter_index", ASCENDING), ("sequence", ASCENDING)],
        )
        docs = await cursor.to_list(length=None)
        for d in docs:
            d.pop("_id", None)
        return docs

    async def delete_modules_for_book(self, book_id: str, student_id: str) -> int:
        """Delete all module documents belonging to a book. Returns deleted count."""
        result = await self._col.delete_many(
            {"book_id": book_id, "student_id": student_id}
        )
        return result.deleted_count

    async def get_progress_stats_for_books(
        self, book_ids: list[str], student_id: str
    ) -> dict[str, dict[str, int]]:
        """Return per-book progress counts in a single bulk query.

        Returns a dict keyed by book_id:
          { "<book_id>": { "modules_started": int, "modules_completed": int } }

        modules_started   = modules where last_message_at is not None
        modules_completed = modules where last_message_at is not None
                            AND current_page >= page_end
        """
        if not book_ids:
            return {}

        cursor = self._col.find(
            {"book_id": {"$in": book_ids}, "student_id": student_id},
            projection={
                "book_id": 1,
                "last_message_at": 1,
                "current_page": 1,
                "page_end": 1,
            },
        )
        docs = await cursor.to_list(length=None)

        # Build zero-initialized accumulators for every requested book_id
        stats: dict[str, dict[str, int]] = {
            bid: {"modules_started": 0, "modules_completed": 0} for bid in book_ids
        }

        for doc in docs:
            bid = doc.get("book_id")
            if bid not in stats:
                continue
            if doc.get("last_message_at") is not None:
                stats[bid]["modules_started"] += 1
                current = doc.get("current_page") or 0
                page_end = doc.get("page_end") or 0
                if page_end > 0 and current >= page_end:
                    stats[bid]["modules_completed"] += 1

        return stats

    async def get_prior_module_ids_ordered(
        self,
        student_id: str,
        book_id: str,
        current_chapter_index: int,
        current_sequence: int,
    ) -> list[dict]:
        """Return all prior module ids/titles/status for race-condition handling."""
        cursor = self._col.find(
            {
                "student_id": student_id,
                "book_id": book_id,
                "$or": [
                    {"chapter_index": {"$lt": current_chapter_index}},
                    {
                        "chapter_index": current_chapter_index,
                        "sequence": {"$lt": current_sequence},
                    },
                ],
            },
            projection={
                "module_id": 1,
                "title": 1,
                "chapter": 1,
                "notes.ai_generated": 1,
                "notes_generation_status": 1,
            },
            sort=[("chapter_index", ASCENDING), ("sequence", ASCENDING)],
        )
        docs = await cursor.to_list(length=None)
        for d in docs:
            d.pop("_id", None)
        return docs
