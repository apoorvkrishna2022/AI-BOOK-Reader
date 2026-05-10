"""Integration tests for book endpoints."""

from __future__ import annotations

import io
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import auth_headers

# Minimal valid PDF bytes (just magic bytes for mock tests)
FAKE_PDF_BYTES = b"%PDF-1.4 fake content for testing"
NOT_A_PDF_BYTES = b"This is not a PDF at all."


@pytest.mark.asyncio
async def test_upload_valid_pdf(client: AsyncClient, test_user: dict, mock_db):
    """POST /books with a valid PDF returns 202 with book_id and status=pending.

    Phase 1 (extract-only) is triggered as a background task; we mock it here
    so the test does not attempt real PDF parsing.
    """
    with (
        patch("app.api.books.save_to_storage", new=AsyncMock(return_value="/tmp/test.pdf")),
        patch("app.api.books.run_extract_only_graph", new=AsyncMock()),
    ):
        resp = await client.post(
            "/books",
            files={"file": ("test.pdf", io.BytesIO(FAKE_PDF_BYTES), "application/pdf")},
            headers=auth_headers(test_user["token"]),
        )

    assert resp.status_code == 202
    body = resp.json()
    assert body["success"] is True
    assert "book_id" in body["data"]
    assert body["data"]["status"] == "pending"
    assert body["data"]["module_count"] == 0


@pytest.mark.asyncio
async def test_upload_without_auth(client: AsyncClient):
    """POST /books without JWT returns 401."""
    resp = await client.post(
        "/books",
        files={"file": ("test.pdf", io.BytesIO(FAKE_PDF_BYTES), "application/pdf")},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_upload_non_pdf_rejected(client: AsyncClient, test_user: dict):
    """POST /books with non-PDF returns 400."""
    from app.errors import InvalidPdfError

    with patch(
        "app.api.books.save_to_storage",
        new=AsyncMock(side_effect=InvalidPdfError("Not a PDF")),
    ):
        resp = await client.post(
            "/books",
            files={"file": ("document.txt", io.BytesIO(NOT_A_PDF_BYTES), "text/plain")},
            headers=auth_headers(test_user["token"]),
        )

    assert resp.status_code == 400
    body = resp.json()
    assert body["success"] is False


@pytest.mark.asyncio
async def test_get_book_modules_pending_status(client: AsyncClient, test_user: dict, mock_db):
    """GET /books/{id}/modules returns status=processing and empty chapters."""
    book_id = str(uuid.uuid4())
    now = __import__("datetime").datetime.utcnow()
    await mock_db.books.insert_one({
        "book_id": book_id,
        "student_id": test_user["student_id"],
        "title": "Test Book",
        "author": None,
        "raw_filename": "test.pdf",
        "storage_path": "/tmp/test.pdf",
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

    resp = await client.get(
        f"/books/{book_id}/modules",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["status"] == "processing"
    assert body["data"]["chapters"] == []


@pytest.mark.asyncio
async def test_get_book_modules_cross_student_returns_403(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """Student A cannot access Student B's book — returns 403."""
    book_id = str(uuid.uuid4())
    now = __import__("datetime").datetime.utcnow()
    await mock_db.books.insert_one({
        "book_id": book_id,
        "student_id": test_user_b["student_id"],  # owned by B
        "title": "B's Book",
        "author": None,
        "raw_filename": "b.pdf",
        "storage_path": "/tmp/b.pdf",
        "status": "ready",
        "error_message": None,
        "ingestion_warnings": [],
        "module_count": 0,
        "upload_timestamp": now,
        "ingestion_started_at": None,
        "ingestion_completed_at": None,
        "created_at": now,
        "updated_at": now,
    })

    # A tries to access B's book
    resp = await client.get(
        f"/books/{book_id}/modules",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403
    body = resp.json()
    assert body["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_get_book_modules_ready_status(client: AsyncClient, test_user: dict, mock_db):
    """GET /books/{id}/modules returns chapters when status=ready."""
    book_id = str(uuid.uuid4())
    now = __import__("datetime").datetime.utcnow()
    await mock_db.books.insert_one({
        "book_id": book_id,
        "student_id": test_user["student_id"],
        "title": "Ready Book",
        "author": None,
        "raw_filename": "ready.pdf",
        "storage_path": "/tmp/ready.pdf",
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

    module_id = f"book_{book_id}_ch1_m1"
    await mock_db.modules.insert_one({
        "module_id": module_id,
        "book_id": book_id,
        "student_id": test_user["student_id"],
        "title": "1.1 Introduction",
        "sequence": 1,
        "chapter": "Chapter 1",
        "chapter_index": 1,
        "page_start": 1,
        "page_end": 5,
        "source_text": "Some text",
        "summary": "",
        "prerequisites": [],
        "key_concepts": [],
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
    })

    resp = await client.get(
        f"/books/{book_id}/modules",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["status"] == "ready"
    assert len(body["data"]["chapters"]) == 1
    assert body["data"]["chapters"][0]["modules"][0]["module_id"] == module_id
