"""Verify the real authentication response sets the required session flags."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import dotenv
import pytest
from fastapi.testclient import TestClient


def _unexpected_external_call(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("This cookie test must not call Ollama or Adzuna.")


@pytest.fixture
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    database_path = (tmp_path / "session-cookie.sqlite3").resolve()
    project_database_path = (Path(__file__).resolve().parents[1] / "app.db").resolve()
    assert database_path != project_database_path

    monkeypatch.setenv("DB_PATH", str(database_path))
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    # app.config imports load_dotenv; make that import a no-op before importing
    # the application so this test never reads the project .env file.
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *_args, **_kwargs: False)

    from app import llm

    monkeypatch.setattr(llm, "chat", _unexpected_external_call)
    monkeypatch.setattr(llm, "embed", _unexpected_external_call)

    from app import db as database

    monkeypatch.setattr(database, "DB_PATH", database_path)

    from app.main import app

    with TestClient(app) as client:
        yield client


def test_auth_set_cookie_is_httponly_and_samesite_lax(isolated_client: TestClient) -> None:
    response = isolated_client.post(
        "/auth/register",
        json={
            "name": "Cookie Test Student",
            "usn": "COOKIE001",
            "email": "cookie-test@example.invalid",
            "password": "CookieTest-Password-123",
        },
    )

    assert response.status_code == 201, response.text
    set_cookie = response.headers.get("set-cookie")
    assert set_cookie is not None, "Registration did not return a Set-Cookie header."

    cookie_attributes = {
        attribute.strip().casefold()
        for attribute in set_cookie.split(";")
    }
    assert "httponly" in cookie_attributes, set_cookie
    assert "samesite=lax" in cookie_attributes, set_cookie
