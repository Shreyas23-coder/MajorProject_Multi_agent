"""Student registration, local session login, and role dependencies."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from typing import Any, Callable

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.db import connect_db

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    usn: str | None = Field(default=None, max_length=40)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def get_optional_user(request: Request) -> dict[str, Any] | None:
    """Load the signed-session user without raising for anonymous requests."""
    user_id = request.session.get("user_id")
    if not isinstance(user_id, int):
        return None
    connection = connect_db()
    try:
        row = connection.execute(
            "SELECT id, usn, name, email, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def require_login(request: Request) -> dict[str, Any]:
    user = get_optional_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return user


def require_role(role: str) -> Callable[..., dict[str, Any]]:
    def dependency(user: dict[str, Any] = Depends(require_login)) -> dict[str, Any]:
        if user["role"] != role and user["role"] != "admin":
            raise HTTPException(status_code=403, detail="This account does not have access.")
        return user

    return dependency


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, request: Request) -> dict[str, Any]:
    name = payload.name.strip()
    email = (payload.email or "").strip().lower() or None
    usn = (payload.usn or "").strip().upper() or None
    if not name or (not email and not usn):
        raise HTTPException(status_code=400, detail="Provide a name and either email or USN.")
    if email and ("@" not in email or email.startswith("@") or email.endswith("@")):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Password must be no more than 72 UTF-8 bytes.")

    password_hash = bcrypt.hashpw(payload.password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    created_at = datetime.now(UTC).isoformat()
    connection = connect_db()
    try:
        with connection:
            cursor = connection.execute(
                "INSERT INTO users (usn, name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, 'student', ?)",
                (usn, name, email, password_hash, created_at),
            )
            user_id = int(cursor.lastrowid)
            connection.execute(
                "INSERT INTO students (user_id) VALUES (?)",
                (user_id,),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="That email or USN is already registered.") from None
    finally:
        connection.close()

    request.session.clear()
    request.session["user_id"] = user_id
    return {"id": user_id, "name": name, "email": email, "usn": usn, "role": "student"}


@router.post("/login")
def login(payload: LoginRequest, request: Request) -> dict[str, Any]:
    identifier = payload.identifier.strip()
    connection = connect_db()
    try:
        row = connection.execute(
            """
            SELECT id, usn, name, email, role, password_hash
            FROM users WHERE lower(email) = lower(?) OR lower(usn) = lower(?)
            LIMIT 1
            """,
            (identifier, identifier),
        ).fetchone()
    finally:
        connection.close()

    valid = False
    if row:
        try:
            valid = bcrypt.checkpw(payload.password.encode("utf-8"), row["password_hash"].encode("ascii"))
        except (ValueError, TypeError):
            valid = False
    if not valid:
        raise HTTPException(status_code=401, detail="Email/USN or password is incorrect.")

    request.session.clear()
    request.session["user_id"] = int(row["id"])
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "email": row["email"],
        "usn": row["usn"],
        "role": row["role"],
    }


@router.post("/logout")
def logout(request: Request) -> dict[str, str]:
    request.session.clear()
    return {"status": "signed out"}


@router.get("/me")
def me(user: dict[str, Any] = Depends(require_login)) -> dict[str, Any]:
    return user
