"""Integration tests for the TOC structure editor endpoints.

  GET  /books/{id}/structure
  PUT  /books/{id}/structure
  POST /books/{id}/process
"""

from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import auth_headers

# A minimal serialised BookStructure dict — two chapters, one section each
_SAMPLE_STRUCTURE = {
    "title": "Test Book",
    "author": "Test Author",
    "total_pages": 100,
    "extraction_method": "toc_bookmark",
    "confidence": 0.95,
    "sections": [
        {
            "level": 1,
            "title": "Chapter 1",
            "page_start": 1,
            "page_end": 50,
            "start_heading": "Chapter 1",
            "is_leaf": False,
            "children": [
                {
                    "level": 2,
                    "title": "1.1 Introduction",
                    "page_start": 1,
                    "page_end": 25,
                    "start_heading": "1.1 Introduction",
                    "is_leaf": True,
                    "children": [],
                },
                {
                    "level": 2,
                    "title": "1.2 Methods",
                    "page_start": 26,
                    "page_end": 50,
                    "start_heading": "1.2 Methods",
                    "is_leaf": True,
                    "children": [],
                },
            ],
        },
        {
            "level": 1,
            "title": "Chapter 2",
            "page_start": 51,
            "page_end": 100,
            "start_heading": "Chapter 2",
            "is_leaf": False,
            "children": [
                {
                    "level": 2,
                    "title": "2.1 Results",
                    "page_start": 51,
                    "page_end": 100,
                    "start_heading": "2.1 Results",
                    "is_leaf": True,
                    "children": [],
                }
            ],
        },
    ],
}

# Minimal valid PUT body matching _SAMPLE_STRUCTURE above
_VALID_PUT_BODY = {
    "chapters": [
        {
            "name": "Chapter 1",
            "sections": [
                {"title": "1.1 Introduction", "page_start": 1, "page_end": 25},
                {"title": "1.2 Methods", "page_start": 26, "page_end": 50},
            ],
        },
        {
            "name": "Chapter 2",
            "sections": [
                {"title": "2.1 Results", "page_start": 51, "page_end": 100},
            ],
        },
    ]
}


def _book_doc(
    book_id: str,
    student_id: str,
    status: str = "extracted",
    book_structure: dict | None = None,
    page_count: int = 100,
) -> dict:
    now = datetime.utcnow()
    return {
        "book_id": book_id,
        "student_id": student_id,
        "title": "Test Book",
        "author": "Test Author",
        "raw_filename": "test.pdf",
        "storage_path": "/tmp/test.pdf",
        "status": status,
        "error_message": None,
        "ingestion_warnings": [],
        "module_count": 0,
        "page_count": page_count,
        "book_structure": book_structure,
        "structure_extracted_at": now if book_structure else None,
        "upload_timestamp": now,
        "ingestion_started_at": now,
        "ingestion_completed_at": None,
        "created_at": now,
        "updated_at": now,
    }


# ---- GET /books/{id}/structure ----


@pytest.mark.asyncio
async def test_get_structure_returns_chapters(
    client: AsyncClient, test_user: dict, mock_db
):
    """GET /books/{id}/structure returns a 2-level chapter/section tree."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    resp = await client.get(
        f"/books/{book_id}/structure",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    assert data["total_pages"] == 100
    assert len(data["chapters"]) == 2
    assert data["chapters"][0]["name"] == "Chapter 1"
    assert len(data["chapters"][0]["sections"]) == 2
    assert data["chapters"][0]["sections"][0]["title"] == "1.1 Introduction"
    assert data["chapters"][1]["name"] == "Chapter 2"


@pytest.mark.asyncio
async def test_get_structure_404_when_not_extracted(
    client: AsyncClient, test_user: dict, mock_db
):
    """GET /books/{id}/structure returns 404 when no structure is stored yet."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], status="processing", book_structure=None)
    )

    resp = await client.get(
        f"/books/{book_id}/structure",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_structure_403_for_another_students_book(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """GET /books/{id}/structure returns 403 when the book belongs to another student."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user_b["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    resp = await client.get(
        f"/books/{book_id}/structure",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403


# ---- PUT /books/{id}/structure ----


@pytest.mark.asyncio
async def test_put_structure_saves_valid_body(
    client: AsyncClient, test_user: dict, mock_db
):
    """PUT /books/{id}/structure with a valid body returns saved=True."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    resp = await client.put(
        f"/books/{book_id}/structure",
        json=_VALID_PUT_BODY,
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["saved"] is True

    # Confirm the structure was persisted in the mock DB
    doc = await mock_db.books.find_one({"book_id": book_id})
    assert doc["book_structure"] is not None
    assert len(doc["book_structure"]["sections"]) == 2


@pytest.mark.asyncio
async def test_put_structure_returns_validation_errors_for_invalid_pages(
    client: AsyncClient, test_user: dict, mock_db
):
    """PUT /books/{id}/structure returns an error payload when page_end > total_pages."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], book_structure=_SAMPLE_STRUCTURE, page_count=50)
    )

    invalid_body = {
        "chapters": [
            {
                "name": "Chapter 1",
                "sections": [
                    {"title": "Section A", "page_start": 1, "page_end": 200},  # > 50 pages
                ],
            }
        ]
    }
    resp = await client.put(
        f"/books/{book_id}/structure",
        json=invalid_body,
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 200  # validation errors returned in body, not HTTP 4xx
    body = resp.json()
    assert body["success"] is False
    assert body["error"] is not None


@pytest.mark.asyncio
async def test_put_structure_rejected_when_processing(
    client: AsyncClient, test_user: dict, mock_db
):
    """PUT /books/{id}/structure returns 400 when the book is still processing."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], status="processing", book_structure=None)
    )

    resp = await client.put(
        f"/books/{book_id}/structure",
        json=_VALID_PUT_BODY,
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_put_structure_rejected_when_pending(
    client: AsyncClient, test_user: dict, mock_db
):
    """PUT /books/{id}/structure returns 400 when the book is pending."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], status="pending", book_structure=None)
    )

    resp = await client.put(
        f"/books/{book_id}/structure",
        json=_VALID_PUT_BODY,
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_put_structure_403_for_another_students_book(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """PUT /books/{id}/structure returns 403 for another student's book."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user_b["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    resp = await client.put(
        f"/books/{book_id}/structure",
        json=_VALID_PUT_BODY,
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_put_structure_pydantic_rejects_page_start_gt_page_end(
    client: AsyncClient, test_user: dict, mock_db
):
    """Pydantic rejects page_start > page_end with 422 before the handler runs."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    bad_body = {
        "chapters": [
            {
                "name": "Chapter 1",
                "sections": [
                    {"title": "Sec A", "page_start": 50, "page_end": 10},  # invalid
                ],
            }
        ]
    }
    resp = await client.put(
        f"/books/{book_id}/structure",
        json=bad_body,
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 422


# ---- POST /books/{id}/process ----


@pytest.mark.asyncio
async def test_process_book_triggers_background_task(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /books/{id}/process returns 202 and enqueues the modules-only task."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    with patch(
        "app.api.books.run_modules_only_graph", new=AsyncMock()
    ):
        resp = await client.post(
            f"/books/{book_id}/process",
            headers=auth_headers(test_user["token"]),
        )

    assert resp.status_code == 202
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["book_id"] == book_id
    assert body["data"]["status"] == "processing"


@pytest.mark.asyncio
async def test_process_book_rejected_when_not_extracted(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /books/{id}/process returns 400 when status is not 'extracted'."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], status="ready", book_structure=_SAMPLE_STRUCTURE)
    )

    resp = await client.post(
        f"/books/{book_id}/process",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_process_book_rejected_when_no_structure(
    client: AsyncClient, test_user: dict, mock_db
):
    """POST /books/{id}/process returns 400 when book_structure is missing."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user["student_id"], book_structure=None)
    )

    resp = await client.post(
        f"/books/{book_id}/process",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_process_book_403_for_another_students_book(
    client: AsyncClient, test_user: dict, test_user_b: dict, mock_db
):
    """POST /books/{id}/process returns 403 for another student's book."""
    book_id = str(uuid.uuid4())
    await mock_db.books.insert_one(
        _book_doc(book_id, test_user_b["student_id"], book_structure=_SAMPLE_STRUCTURE)
    )

    resp = await client.post(
        f"/books/{book_id}/process",
        headers=auth_headers(test_user["token"]),
    )
    assert resp.status_code == 403
