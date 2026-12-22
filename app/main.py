"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
import secrets
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.auth import require_role, router as auth_router
from app.config import PROJECT_ROOT, SESSION_SECRET
from app.db import check_db, init_db
from app.phase1.routes import router as phase1_router
from app.phase2.routes import router as phase2_router
from app.phase2.profile import load_profile

STATIC_DIR = PROJECT_ROOT / "app" / "static"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize the local database when the server starts."""
    init_db()
    yield


app = FastAPI(
    title="VTU Agentic Knowledge Engine",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET or secrets.token_urlsafe(32),
    same_site="lax",
    max_age=60 * 60 * 24 * 7,
    https_only=False,
)
app.include_router(auth_router)
app.include_router(phase1_router)
app.include_router(phase2_router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Report that the API and its local database are reachable."""
    check_db()
    return {"status": "ok", "database": "ok"}


@app.get("/profile/me", include_in_schema=False)
def my_profile(user: dict[str, Any] = Depends(require_role("student"))) -> dict[str, Any]:
    """Return the profile for the student authenticated by this session."""
    return load_profile(int(user["id"]))
