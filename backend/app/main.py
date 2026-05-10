"""FastAPI application factory.

Wires together: DB lifecycle, middleware stack, routers, error handlers.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db.client import connect, disconnect
from app.db.indexes import ensure_indexes
from app.errors import AppError
from app.logging_config import configure_logging
from app.middleware.error_handler import app_error_handler, unhandled_error_handler
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestIdMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: connect DB, create indexes. Shutdown: close connection."""
    configure_logging()
    await connect()
    db = __import__("app.db.client", fromlist=["get_db"]).get_db()
    await ensure_indexes(db)
    yield
    await disconnect()


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI-Powered Book Learning Platform",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ---- Middleware (outermost first) ----
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(RateLimitMiddleware)

    # ---- Error handlers ----
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)  # type: ignore[arg-type]

    # ---- Routers ----
    from app.api.auth import router as auth_router
    from app.api.books import router as books_router
    from app.api.modules import router as modules_router
    from app.api.notes import router as notes_router

    app.include_router(auth_router)
    app.include_router(books_router)
    app.include_router(modules_router)
    app.include_router(notes_router)

    # ---- Health endpoint (no auth) ----
    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok", "version": "1.0.0", "env": settings.APP_ENV}

    return app


app = create_app()
