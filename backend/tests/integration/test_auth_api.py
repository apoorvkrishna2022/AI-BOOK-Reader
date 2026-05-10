"""Integration tests for auth endpoints."""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import AsyncClient

from tests.conftest import auth_headers


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    resp = await client.post("/auth/register", json={
        "email": "newuser@example.com",
        "password": "securepassword123",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body["success"] is True
    assert "student_id" in body["data"]
    assert body["data"]["email"] == "newuser@example.com"


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    payload = {"email": "dup@example.com", "password": "password123"}
    await client.post("/auth/register", json=payload)
    resp = await client.post("/auth/register", json=payload)
    assert resp.status_code == 409
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "CONFLICT"


@pytest.mark.asyncio
async def test_register_short_password(client: AsyncClient):
    resp = await client.post("/auth/register", json={
        "email": "user@example.com",
        "password": "short",
    })
    assert resp.status_code == 422  # Pydantic validation


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, test_user: dict):
    resp = await client.post("/auth/login", json={
        "email": test_user["email"],
        "password": test_user["password"],
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert "access_token" in body["data"]
    assert body["data"]["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, test_user: dict):
    resp = await client.post("/auth/login", json={
        "email": test_user["email"],
        "password": "wrongpassword",
    })
    assert resp.status_code == 401
    body = resp.json()
    assert body["success"] is False


@pytest.mark.asyncio
async def test_login_unknown_email(client: AsyncClient):
    resp = await client.post("/auth/login", json={
        "email": "unknown@example.com",
        "password": "anypassword",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_requires_jwt(client: AsyncClient):
    resp = await client.get("/books/nonexistent/modules")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_with_invalid_token(client: AsyncClient):
    resp = await client.get(
        "/books/nonexistent/modules",
        headers={"Authorization": "Bearer invalidtoken"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_health_endpoint_no_auth(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
