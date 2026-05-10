"""Local filesystem PDF storage.

Abstracted via a protocol so the implementation can be swapped for S3 in v1.1
without changing callers.
"""

from __future__ import annotations

import os
import uuid
from typing import Protocol

from fastapi import UploadFile

from app.config import settings
from app.errors import InvalidPdfError

PDF_MAGIC = b"%PDF"


class StorageBackend(Protocol):
    async def save(self, file: UploadFile) -> str: ...
    def read(self, path: str) -> bytes: ...


class LocalStorage:
    """Stores files in STORAGE_LOCAL_DIR on the local filesystem."""

    def __init__(self, base_dir: str | None = None) -> None:
        self._base = base_dir or settings.STORAGE_LOCAL_DIR
        os.makedirs(self._base, exist_ok=True)

    async def save(self, file: UploadFile) -> str:
        filename = f"{uuid.uuid4()}.pdf"
        path = os.path.join(self._base, filename)
        content = await file.read()
        # Validate magic bytes before persisting
        if content[:4] != PDF_MAGIC:
            raise InvalidPdfError("File is not a valid PDF (magic bytes mismatch).")
        with open(path, "wb") as fh:
            fh.write(content)
        return path

    def read(self, path: str) -> bytes:
        if not os.path.exists(path):
            raise FileNotFoundError(f"Storage file not found: {path}")
        with open(path, "rb") as fh:
            data = fh.read()
        if data[:4] != PDF_MAGIC:
            raise InvalidPdfError("Stored file failed magic-byte check.")
        return data


_storage: LocalStorage | None = None


def get_storage() -> LocalStorage:
    global _storage  # noqa: PLW0603
    if _storage is None:
        _storage = LocalStorage()
    return _storage


async def save_to_storage(file: UploadFile) -> str:
    return await get_storage().save(file)


def read_storage(path: str) -> bytes:
    return get_storage().read(path)


def delete_from_storage(path: str) -> None:
    """Remove a stored file, ignoring FileNotFoundError.

    Safe to call even when the file has already been cleaned up.
    """
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
