"""FastAPI application entrypoint.

Tables are created at startup so a fresh ``docker compose up`` is fully
self-contained. Run with: ``uvicorn app.main:app``.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import jobs
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI-Powered Transaction Processing Pipeline",
        version="1.0.0",
        description="Upload a transactions CSV, process it asynchronously, poll for results.",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["health"])
    def health() -> dict:
        return {"status": "ok"}

    app.include_router(jobs.router)
    return app


app = create_app()
