"""One-shot migration: recalculate estimated_read_time for all modules.

Formula: max(1, (page_end - page_start + 1) * 2) minutes.

Run with:  uv run python scripts/fix_read_times.py
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings


async def main() -> None:
    client = AsyncIOMotorClient(settings.MONGO_URI)
    db = client[settings.MONGO_DB_NAME]
    col = db["modules"]

    cursor = col.find({}, {"module_id": 1, "page_start": 1, "page_end": 1})
    updated = 0
    async for doc in cursor:
        page_start = doc.get("page_start", 1)
        page_end = doc.get("page_end", 1)
        read_time = max(1, (page_end - page_start + 1) * 2)
        await col.update_one(
            {"_id": doc["_id"]},
            {"$set": {"estimated_read_time": read_time}},
        )
        updated += 1

    print(f"Updated {updated} modules.")
    client.close()


if __name__ == "__main__":
    asyncio.run(main())
