"""Integration tests for notes endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import auth_headers


async def _insert_module_with_notes(
    mock_db, student_id: str, book_id: str, notes=None, history=None, status="idle"
) -> str:
    module_id = f"book_{book_id}_ch1_m1"
    now = datetime.utcnow()
    doc = {
        "module_id": module_id,
        "book_id": book_id,
        "student_id": student_id,
        "title": "1.1 Introduction",
        "sequence": 1,
        "chapter": "Chapter 1",
        "chapter_index": 1,
        "page_start": 1,
        "page_end": 5,
        "source_text": "Source text here.",
        "summary": "Summary",
        "prerequisites": [],
        "key_concepts": ["concept a"],
        "estimated_read_time": 3,
        "has_non_text_content": False,
        "ingestion_warnings": [],
        "conversation_history": history or [],
        "notes": notes,
        "notes_generation_status": status,
        "notes_generation_started_at": None,
        "last_message_at": None,
        "created_at": now,
        "updated_at": now,
    }
    await mock_db.modules.insert_one(doc)
    return module_id


async def _insert_book(mock_db, student_id: str) -> str:
    book_id = str(uuid.uuid4())
    now = datetime.utcnow()
    await mock_db.books.insert_one({
        "book_id": book_id,
        "student_id": student_id,
        "title": "Test Book",
        "author": None,
        "raw_filename": "t.pdf",
        "storage_path": "/tmp/t.pdf",
        "status": "ready",
        "error_message": None,
        "ingestion_warnings": [],
        "module_count": 1,
        "upload_timestamp": now,
        "ingestion_started_at": now,
        "ingestion_completed_at": now,
        "created_at": now,
        "updated_at": now,
    })
    return book_id


@pytest.mark.asyncio
async def test_get_notes_returns_null_when_none(
    client: AsyncClient, test_user: dict, mock_db
):
    """GET /modules/{id}/notes returns {notes: null} with 200 — not 404."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id, notes=None
    )

    resp = await client.get(
        f"/modules/{module_id}/notes",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["notes"] is None


@pytest.mark.asyncio
async def test_get_notes_returns_existing_notes(
    client: AsyncClient, test_user: dict, mock_db
):
    """GET /modules/{id}/notes returns full notes object when present."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    notes_obj = {
        "ai_generated": {
            "summary": "This module covered reference frames and their importance.",
            "notable_questions": ["What is an inertial frame?"],
            "generated_at": datetime.utcnow().isoformat(),
            "model": "claude-sonnet-4-6",
        },
        "student_edits": {
            "summary": None,
            "annotations": [],
            "updated_at": None,
        },
    }
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id, notes=notes_obj
    )

    resp = await client.get(
        f"/modules/{module_id}/notes",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["notes"] is not None
    assert "ai_generated" in body["data"]["notes"]


@pytest.mark.asyncio
async def test_get_notes_cross_student_returns_403(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """Student A cannot read Student B's notes."""
    book_id = await _insert_book(mock_db, test_user_b["student_id"])
    module_id = await _insert_module_with_notes(
        mock_db, test_user_b["student_id"], book_id
    )

    resp = await client.get(
        f"/modules/{module_id}/notes",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_generate_notes_returns_202(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /modules/{id}/notes/generate returns 202 with status=in_progress."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    # Need >= 2 student turns
    history = [
        {"role": "assistant", "content": "Welcome!", "timestamp": datetime.utcnow(), "is_synthetic_opening": True, "is_recap": False},
        {"role": "user", "content": "What is an inertial frame?", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "assistant", "content": "Great question!", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "user", "content": "Can you give an example?", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "assistant", "content": "Sure!", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
    ]
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id, history=history
    )

    with patch(
        "app.api.notes.generate_notes_for_module",
        new=AsyncMock(return_value={"skipped": False, "module_id": module_id}),
    ):
        resp = await client.post(
            f"/modules/{module_id}/notes/generate",
            headers=auth_headers(test_user["token"]),
        )

    assert resp.status_code == 202
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["status"] == "in_progress"


@pytest.mark.asyncio
async def test_generate_notes_skipped_insufficient_interaction(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /modules/{id}/notes/generate skips if < 2 student turns."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    # Only 1 student turn
    history = [
        {"role": "user", "content": "Hello", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "assistant", "content": "Hi!", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
    ]
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id, history=history
    )

    resp = await client.post(
        f"/modules/{module_id}/notes/generate",
        headers=auth_headers(test_user["token"]),
    )
    body = resp.json()
    assert body["data"]["status"] == "skipped"
    assert body["data"]["reason"] == "insufficient_interaction"


@pytest.mark.asyncio
async def test_generate_notes_idempotent(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /modules/{id}/notes/generate when in_progress returns 202 without re-enqueuing."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    history = [
        {"role": "user", "content": "Q1", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "assistant", "content": "A1", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "user", "content": "Q2", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
        {"role": "assistant", "content": "A2", "timestamp": datetime.utcnow(), "is_synthetic_opening": False, "is_recap": False},
    ]
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id,
        history=history,
        status="in_progress",
    )

    resp = await client.post(
        f"/modules/{module_id}/notes/generate",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 202
    body = resp.json()
    assert body["data"]["status"] == "in_progress"


@pytest.mark.asyncio
async def test_put_notes_updates_student_edits(
    client: AsyncClient, test_user: dict, mock_db
):
    """PUT /modules/{id}/notes updates student_edits without touching ai_generated."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    notes_obj = {
        "ai_generated": {
            "summary": "AI-generated summary here.",
            "notable_questions": [],
            "generated_at": datetime.utcnow().isoformat(),
            "model": "claude-sonnet-4-6",
        },
        "student_edits": {
            "summary": None,
            "annotations": [],
            "updated_at": None,
        },
    }
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id, notes=notes_obj, status="completed"
    )

    resp = await client.put(
        f"/modules/{module_id}/notes",
        json={"summary": "My edited summary", "annotations": ["Note 1"]},
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    notes = body["data"]["notes"]
    # ai_generated must be unchanged
    assert notes["ai_generated"]["summary"] == "AI-generated summary here."
    # student_edits updated
    assert notes["student_edits"]["summary"] == "My edited summary"
    assert "Note 1" in notes["student_edits"]["annotations"]


@pytest.mark.asyncio
async def test_put_notes_returns_409_when_no_ai_generated(
    client: AsyncClient, test_user: dict, mock_db
):
    """PUT /modules/{id}/notes returns 409 when notes not yet generated."""
    book_id = await _insert_book(mock_db, test_user["student_id"])
    module_id = await _insert_module_with_notes(
        mock_db, test_user["student_id"], book_id, notes=None
    )

    resp = await client.put(
        f"/modules/{module_id}/notes",
        json={"summary": "My summary", "annotations": []},
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"]["code"] == "CONFLICT"
