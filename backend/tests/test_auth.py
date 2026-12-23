"""Tests for authentication endpoints and account lifecycle."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import UploadedImage, User


def _register(
    client: TestClient,
    *,
    name: str = "Ada Lovelace",
    email: str = "ada@example.com",
    password: str = "correct-horse-9",
):
    return client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def _login(
    client: TestClient,
    *,
    email: str = "ada@example.com",
    password: str = "correct-horse-9",
):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )


def test_register_normalizes_email_and_returns_user(client: TestClient) -> None:
    resp = _register(client, name="  Ada Lovelace  ", email="  Ada@Example.COM ")
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Ada Lovelace"
    assert data["email"] == "ada@example.com"
    assert "id" in data
    assert data["created_at"].endswith("Z")
    assert "password" not in data
    assert "password_hash" not in data


def test_register_rejects_duplicate_and_weak_password(client: TestClient) -> None:
    first = _register(client)
    assert first.status_code == 201

    dup = _register(client, email="ADA@example.com")
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

    weak = _register(client, email="short@example.com", password="short")
    assert weak.status_code == 422
    assert weak.json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_sets_httponly_cookie_and_me_works(
    client: TestClient, test_settings: Settings
) -> None:
    _register(client)
    login_resp = _login(client)
    assert login_resp.status_code == 200

    set_cookie = login_resp.headers.get("set-cookie", "").lower()
    assert f"{test_settings.cookie_name}=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "ada@example.com"


def test_login_invalid_credentials_uses_generic_error(client: TestClient) -> None:
    _register(client)
    bad_pw = _login(client, password="wrong-password")
    unknown = _login(client, email="nobody@example.com", password="wrong-password")

    assert bad_pw.status_code == 401
    assert unknown.status_code == 401
    assert bad_pw.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_me_requires_valid_cookie(client: TestClient, test_settings: Settings) -> None:
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHORIZED"

    client.cookies.set(test_settings.cookie_name, "not-a-real-jwt")
    tampered = client.get("/api/auth/me")
    assert tampered.status_code == 401


def test_patch_me_updates_name(client: TestClient) -> None:
    _register(client)
    _login(client)

    resp = client.patch("/api/auth/me", json={"name": "Augusta Ada"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Augusta Ada"

    blank = client.patch("/api/auth/me", json={"name": "   "})
    assert blank.status_code == 422


def test_change_password_revokes_previous_token(
    client: TestClient, test_settings: Settings
) -> None:
    _register(client)
    login_resp = _login(client)
    old_cookie = login_resp.cookies.get(test_settings.cookie_name)
    assert old_cookie

    wrong = client.post(
        "/api/auth/password",
        json={"current_password": "wrong", "new_password": "new-password-123"},
    )
    assert wrong.status_code == 400

    same = client.post(
        "/api/auth/password",
        json={"current_password": "correct-horse-9", "new_password": "correct-horse-9"},
    )
    assert same.status_code == 400

    ok = client.post(
        "/api/auth/password",
        json={"current_password": "correct-horse-9", "new_password": "new-password-123"},
    )
    assert ok.status_code == 204
    new_cookie = ok.cookies.get(test_settings.cookie_name)
    assert new_cookie and new_cookie != old_cookie

    # Current refreshed cookie still works.
    assert client.get("/api/auth/me").status_code == 200

    # Old cookie must be rejected.
    client.cookies.set(test_settings.cookie_name, old_cookie)
    assert client.get("/api/auth/me").status_code == 401

    # Old password fails, new password succeeds.
    client.cookies.clear()
    assert _login(client, password="correct-horse-9").status_code == 401
    assert _login(client, password="new-password-123").status_code == 200


def test_logout_revokes_token_server_side(
    client: TestClient, test_settings: Settings
) -> None:
    _register(client)
    login_resp = _login(client)
    token = login_resp.cookies.get(test_settings.cookie_name)
    assert token

    logout_resp = client.post("/api/auth/logout")
    assert logout_resp.status_code == 204

    client.cookies.set(test_settings.cookie_name, token)
    assert client.get("/api/auth/me").status_code == 401


def test_delete_account_purges_user_data_and_files(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    u1_resp = _register(client, email="u1@example.com")
    u2_resp = _register(client, email="u2@example.com")
    u1_id = u1_resp.json()["id"]
    u2_id = u2_resp.json()["id"]

    upload_dir = Path(test_settings.upload_dir)
    u1_file = upload_dir / "u1-image.jpg"
    u2_file = upload_dir / "u2-image.jpg"
    u1_file.write_bytes(b"fake-jpg-u1")
    u2_file.write_bytes(b"fake-jpg-u2")

    db_session.add(
        UploadedImage(
            user_id=u1_id,
            storage_key="u1-image.jpg",
            original_filename="photo1.jpg",
            content_type="image/jpeg",
            format="JPEG",
            width=100,
            height=100,
            size_bytes=11,
            exif_json={},
        )
    )
    db_session.add(
        UploadedImage(
            user_id=u2_id,
            storage_key="u2-image.jpg",
            original_filename="photo2.jpg",
            content_type="image/jpeg",
            format="JPEG",
            width=100,
            height=100,
            size_bytes=11,
            exif_json={},
        )
    )
    db_session.commit()

    _login(client, email="u1@example.com")

    bad_pw = client.request(
        "DELETE", "/api/auth/me", json={"password": "wrong-password"}
    )
    assert bad_pw.status_code == 400
    assert u1_file.exists()

    ok = client.request(
        "DELETE", "/api/auth/me", json={"password": "correct-horse-9"}
    )
    assert ok.status_code == 204
    assert not u1_file.exists()
    assert u2_file.exists()
    assert db_session.get(User, u1_id) is None
    assert (
        db_session.scalar(
            select(UploadedImage).where(UploadedImage.user_id == u1_id)
        )
        is None
    )
    assert db_session.get(User, u2_id) is not None
