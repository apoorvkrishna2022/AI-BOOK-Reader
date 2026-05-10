"""Integration tests for module endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import auth_headers


async def _insert_module(mock_db, student_id: str, book_id: str, **overrides) -> str:
    """Helper to insert a test module and return module_id."""
    module_id = overrides.pop("module_id", f"book_{book_id}_ch1_m1")
    now = datetime.utcnow()
    doc = {
        "module_id": module_id,
        "book_id": book_id,
        "student_id": student_id,
        "title": "1.1 Reference Frames",
        "sequence": 1,
        "chapter": "Chapter 1: Motion",
        "chapter_index": 1,
        "page_start": 1,
        "page_end": 5,
        "source_text": "Physics text " * 100,
        "summary": "Summary",
        "prerequisites": [],
        "key_concepts": ["inertial frame"],
        "estimated_read_time": 5,
        "has_non_text_content": False,
        "ingestion_warnings": [],
        "conversation_history": [],
        "notes": None,
        "notes_generation_status": "idle",
        "notes_generation_started_at": None,
        "last_message_at": None,
        "created_at": now,
        "updated_at": now,
    }
    doc.update(overrides)
    await mock_db.modules.insert_one(doc)
    return module_id


async def _insert_ready_book(mock_db, student_id: str) -> str:
    """Helper to insert a ready book."""
    book_id = str(uuid.uuid4())
    now = datetime.utcnow()
    await mock_db.books.insert_one({
        "book_id": book_id,
        "student_id": student_id,
        "title": "Test Book",
        "author": None,
        "raw_filename": "test.pdf",
        "storage_path": "/tmp/test.pdf",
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
async def test_get_module_generates_opening_message(
    client: AsyncClient, test_user: dict, mock_db
):
    """GET /modules/{id} on empty history → synthetic opening message generated."""
    book_id = await _insert_ready_book(mock_db, test_user["student_id"])
    module_id = await _insert_module(mock_db, test_user["student_id"], book_id)

    fake_opening = "Welcome to Reference Frames! We'll explore inertial frames. Where would you like to start?"

    with patch(
        "app.api.modules.generate_opening_message",
        new=AsyncMock(return_value=__import__("app.models.module", fromlist=["ConversationTurn"]).ConversationTurn(
            role="assistant",
            content=fake_opening,
            timestamp=datetime.utcnow(),
            is_synthetic_opening=True,
        )),
    ):
        resp = await client.get(
            f"/modules/{module_id}",
            headers=auth_headers(test_user["token"]),
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["module_id"] == module_id


@pytest.mark.asyncio
async def test_get_module_cross_student_returns_403(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """Student A cannot access Student B's module — returns 403."""
    book_id = await _insert_ready_book(mock_db, test_user_b["student_id"])
    module_id = await _insert_module(mock_db, test_user_b["student_id"], book_id)

    resp = await client.get(
        f"/modules/{module_id}",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_module_book_processing_returns_409(
    client: AsyncClient, test_user: dict, mock_db
):
    """GET /modules/{id} returns 409 when book is still processing."""
    book_id = str(uuid.uuid4())
    now = datetime.utcnow()
    await mock_db.books.insert_one({
        "book_id": book_id,
        "student_id": test_user["student_id"],
        "title": "Pending Book",
        "author": None,
        "raw_filename": "p.pdf",
        "storage_path": "/tmp/p.pdf",
        "status": "processing",
        "error_message": None,
        "ingestion_warnings": [],
        "module_count": 0,
        "upload_timestamp": now,
        "ingestion_started_at": now,
        "ingestion_completed_at": None,
        "created_at": now,
        "updated_at": now,
    })
    module_id = await _insert_module(mock_db, test_user["student_id"], book_id)

    resp = await client.get(
        f"/modules/{module_id}",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_post_message_empty_rejected(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /modules/{id}/messages with empty message returns 422 (Pydantic validation)."""
    book_id = await _insert_ready_book(mock_db, test_user["student_id"])
    module_id = await _insert_module(mock_db, test_user["student_id"], book_id)

    resp = await client.post(
        f"/modules/{module_id}/messages",
        json={"message": ""},
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code in (400, 422)


@pytest.mark.asyncio
async def test_post_message_too_long_rejected(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /modules/{id}/messages with >2000 chars returns 422."""
    book_id = await _insert_ready_book(mock_db, test_user["student_id"])
    module_id = await _insert_module(mock_db, test_user["student_id"], book_id)

    resp = await client.post(
        f"/modules/{module_id}/messages",
        json={"message": "x" * 2001},
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_post_message_success(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /modules/{id}/messages returns assistant response."""
    book_id = await _insert_ready_book(mock_db, test_user["student_id"])
    module_id = await _insert_module(mock_db, test_user["student_id"], book_id)

    with (
        patch(
            "app.api.modules.assemble_context",
            new=AsyncMock(return_value=__import__("app.services.context.assembler", fromlist=["AnthropicMessagesPayload"]).AnthropicMessagesPayload(
                model="claude-sonnet-4-6",
                system="You are a tutor.",
                messages=[{"role": "user", "content": "What is this?"}],
                max_tokens=1500,
                token_estimate=100,
            )),
        ),
        patch(
            "app.api.modules.ai_client.complete",
            new=AsyncMock(return_value="This is the AI response."),
        ),
    ):
        resp = await client.post(
            f"/modules/{module_id}/messages",
            json={"message": "What is a reference frame?"},
            headers=auth_headers(test_user["token"]),
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["role"] == "assistant"
    assert body["data"]["content"] == "This is the AI response."
    assert "context_token_estimate" in body["data"]


@pytest.mark.asyncio
async def test_post_message_cross_student_returns_403(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """Student A cannot post to Student B's module."""
    book_id = await _insert_ready_book(mock_db, test_user_b["student_id"])
    module_id = await _insert_module(mock_db, test_user_b["student_id"], book_id)

    resp = await client.post(
        f"/modules/{module_id}/messages",
        json={"message": "Hello"},
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403
