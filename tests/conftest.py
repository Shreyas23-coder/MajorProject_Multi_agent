"""Keep tests away from local secrets, databases, and external services."""

from __future__ import annotations

import os
import socket
import tempfile
from pathlib import Path

import dotenv
import pytest


# Test modules import application modules during collection. Disable dotenv
# before that happens so importing app.config never reads the project .env.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
for _name in ("JOB_PROVIDER", "JSEARCH_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY"):
    os.environ[_name] = ""
os.environ["DB_PATH"] = str(Path(tempfile.gettempdir()) / "vtu-pytest-collection-only.sqlite3")
dotenv.load_dotenv = lambda *_args, **_kwargs: False


_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _host_from_address(address):
    host = address[0] if isinstance(address, tuple) else address
    if isinstance(host, bytes):
        host = host.decode("ascii", errors="ignore")
    return str(host).strip().strip("[]").casefold().rstrip(".")


def _deny_non_loopback(host):
    normalized = _host_from_address(host)
    if normalized not in _LOOPBACK_HOSTS:
        raise AssertionError(f"External network access is disabled in tests (host={normalized}).")


def _guard_socket_connect(original):
    def guarded_connect(sock, address):
        _deny_non_loopback(address)
        return original(sock, address)

    return guarded_connect


def _guard_name_lookup(original):
    def guarded_getaddrinfo(host, *args, **kwargs):
        _deny_non_loopback(host)
        return original(host, *args, **kwargs)

    return guarded_getaddrinfo


@pytest.fixture(autouse=True)
def isolate_test_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Use a fresh temporary SQLite file and fail closed on network access."""
    database_path = (tmp_path / "test-app.sqlite3").resolve()
    project_database = (Path(__file__).resolve().parents[1] / "app.db").resolve()
    assert database_path != project_database

    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("DB_PATH", str(database_path))
    for name in ("JOB_PROVIDER", "JSEARCH_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY"):
        monkeypatch.setenv(name, "")
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *_args, **_kwargs: False)

    # app.db is imported by test modules during collection, so redirect its
    # already-imported path as well as the environment variable.
    import app.config as config
    import app.db as database

    monkeypatch.setattr(config, "DB_PATH", database_path)
    monkeypatch.setattr(database, "DB_PATH", database_path)
    monkeypatch.setattr(config, "ADZUNA_APP_ID", "")
    monkeypatch.setattr(config, "ADZUNA_APP_KEY", "")

    # Allow only local TestClient/socketpair connections; deny DNS and socket
    # connections to every non-loopback host, covering HTTP client libraries.
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_getaddrinfo = socket.getaddrinfo
    monkeypatch.setattr(socket.socket, "connect", _guard_socket_connect(original_connect))
    monkeypatch.setattr(socket.socket, "connect_ex", _guard_socket_connect(original_connect_ex))
    monkeypatch.setattr(socket, "getaddrinfo", _guard_name_lookup(original_getaddrinfo))

