"""FastAPI application factory serving /api and the built Vue SPA in one process."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import auth, billing, chat, demo_shop, health, projects, runs, share
from backend.chaos.runner import mark_interrupted_runs_on_startup, shutdown_chaos_tasks
from backend.config import get_settings
from backend.db import models as _models  # noqa: F401
from backend.db.base import Base
from backend.db.session import dispose_engine, get_engine, init_engine, wait_for_database
from backend.errors import AppError, register_error_handlers
from backend.logging_config import configure_logging, request_id_var

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    settings.ensure_dirs()
    init_engine(settings)
    await wait_for_database()
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await mark_interrupted_runs_on_startup()
    logger.info("PayParakh started (env=%s).", settings.app_env)
    try:
        yield
    finally:
        await shutdown_chaos_tasks()
        await dispose_engine()
        logger.info("PayParakh stopped cleanly.")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    register_error_handlers(app)
    app.add_middleware(GZipMiddleware, minimum_size=500)

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id_var.set(req_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            latency_ms = int((time.perf_counter() - started) * 1000)
            request_id_var.reset(token)

        response.headers["X-Request-ID"] = req_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme).lower()
        if proto == "https" or settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )

        path = request.url.path
        if path.startswith("/assets/") and response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        elif response.status_code == 200 and path.endswith(".html"):
            response.headers["Cache-Control"] = "no-cache"

        if path.startswith("/api/"):
            logger.info(
                "HTTP request",
                extra={
                    "method": request.method,
                    "path": path,
                    "status_code": response.status_code,
                    "latency_ms": latency_ms,
                },
            )
        return response

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(projects.router)
    app.include_router(demo_shop.router)
    app.include_router(runs.router)
    app.include_router(share.router)
    app.include_router(billing.router)
    app.include_router(chat.router)

    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise AppError(
                code="not_found",
                message="API endpoint not found.",
                status_code=404,
            )

        index_file = STATIC_DIR / "index.html"
        if not index_file.is_file():
            return JSONResponse(
                {
                    "app": settings.app_name,
                    "status": "api-only",
                    "message": "Frontend not built yet. Run python run_local.py --build.",
                }
            )

        requested = (STATIC_DIR / full_path).resolve()
        if (
            full_path
            and requested.is_file()
            and STATIC_DIR.resolve() in requested.parents
        ):
            return FileResponse(requested)

        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
