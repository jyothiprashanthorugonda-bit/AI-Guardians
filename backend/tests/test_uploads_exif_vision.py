"""Tests for image upload, validation, EXIF extraction, offline geolocation, and vision."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import User
from app.modules.exif.geolocation import reverse_geocode_offline
from app.modules.exif.service import MISSING_EXIF_NOTE, extract_exif_from_bytes
from app.modules.image_processing.service import MAX_UPLOAD_BYTES
from app.modules.uploads.service import run_image_vision_analysis
from app.providers.errors import ProviderError


def _register_and_login(client: TestClient, email: str = "img@example.com") -> str:
    reg = client.post(
        "/api/auth/register",
        json={"name": "Image User", "email": email, "password": "strong-password-1"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "strong-password-1"},
    )
    assert login.status_code == 200
    return reg.json()["id"]


def _make_image_bytes(
    fmt: str = "PNG", size: tuple[int, int] = (64, 48), color: tuple[int, int, int] = (40, 80, 120)
) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (80, 60), (20, 60, 100))
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    exif[0x0110] = "Model X"
    exif[0x0131] = "Adobe Photoshop 25.0"
    exif_ifd = exif.get_ifd(0x8769)
    exif_ifd[0x9003] = "2024:05:10 14:22:30"
    gps_ifd = exif.get_ifd(0x8825)
    gps_ifd[1] = "N"
    gps_ifd[2] = (51.0, 30.0, 26.0)
    gps_ifd[3] = "W"
    gps_ifd[4] = (0.0, 7.0, 39.0)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


@pytest.mark.parametrize(
    ("fmt", "filename", "mime"),
    [
        ("JPEG", "photo.jpg", "image/jpeg"),
        ("PNG", "photo.png", "image/png"),
        ("WEBP", "photo.webp", "image/webp"),
    ],
)
def test_upload_valid_formats_and_owner_serving(
    client: TestClient, test_settings: Settings, fmt: str, filename: str, mime: str
) -> None:
    _register_and_login(client, "owner@example.com")
    raw = _make_image_bytes(fmt=fmt)
    resp = client.post(
        "/api/verify/upload",
        files={"file": (filename, raw, mime)},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert set(data.keys()) == {"image_id", "width", "height", "format", "size_bytes"}
    assert data["format"] == fmt
    assert data["width"] == 64
    assert data["height"] == 48

    # Stored file must use a random UUID filename, never original filename.
    stored_files = list(Path(test_settings.upload_dir).iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].name != filename

    # Owner can fetch image bytes with nosniff and private cache headers.
    fetch = client.get(f"/api/images/{data['image_id']}")
    assert fetch.status_code == 200
    assert fetch.headers["content-type"] == mime
    assert fetch.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in fetch.headers["cache-control"]


def test_other_user_gets_404_for_image_and_metadata(client: TestClient) -> None:
    _register_and_login(client, "alice@example.com")
    up = client.post(
        "/api/verify/upload",
        files={"file": ("a.png", _make_image_bytes("PNG"), "image/png")},
    )
    image_id = up.json()["image_id"]

    client.post("/api/auth/logout")
    _register_and_login(client, "bob@example.com")

    assert client.get(f"/api/images/{image_id}").status_code == 404
    assert client.get(f"/api/images/{image_id}/metadata").status_code == 404
    assert client.post(f"/api/images/{image_id}/vision").status_code == 404


def test_rejects_renamed_corrupt_empty_gif_and_oversized_files(
    client: TestClient,
) -> None:
    _register_and_login(client)

    renamed = client.post(
        "/api/verify/upload",
        files={"file": ("evil.jpg", b"not really an image", "image/jpeg")},
    )
    assert renamed.status_code == 400
    assert renamed.json()["error"]["code"] == "INVALID_IMAGE"

    empty = client.post(
        "/api/verify/upload",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "EMPTY_FILE"

    gif = client.post(
        "/api/verify/upload",
        files={"file": ("anim.gif", _make_image_bytes("GIF"), "image/gif")},
    )
    assert gif.status_code == 400
    assert gif.json()["error"]["code"] == "UNSUPPORTED_IMAGE_FORMAT"

    oversized = client.post(
        "/api/verify/upload",
        files={"file": ("big.jpg", b"x" * (MAX_UPLOAD_BYTES + 1), "image/jpeg")},
    )
    assert oversized.status_code == 413
    assert oversized.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_missing_exif_is_reported_neutrally(client: TestClient) -> None:
    _register_and_login(client)
    up = client.post(
        "/api/verify/upload",
        files={"file": ("plain.png", _make_image_bytes("PNG"), "image/png")},
    )
    image_id = up.json()["image_id"]

    meta_resp = client.get(f"/api/images/{image_id}/metadata")
    assert meta_resp.status_code == 200
    meta = meta_resp.json()["metadata"]
    assert meta["available"] is False
    assert meta["status"] == "UNKNOWN"
    assert meta["note"] == MISSING_EXIF_NOTE


def test_exif_extracted_before_reencoding_and_stripped_from_stored_copy(
    client: TestClient, test_settings: Settings
) -> None:
    _register_and_login(client)
    raw_jpeg = _make_jpeg_with_exif()
    up = client.post(
        "/api/verify/upload",
        files={"file": ("london.jpg", raw_jpeg, "image/jpeg")},
    )
    assert up.status_code == 201
    image_id = up.json()["image_id"]

    meta_resp = client.get(f"/api/images/{image_id}/metadata")
    assert meta_resp.status_code == 200
    meta = meta_resp.json()["metadata"]
    assert meta["available"] is True
    assert meta["fields"]["camera_make"] == "TestCam"
    assert meta["fields"]["camera_model"] == "Model X"
    assert meta["fields"]["datetime_original"] == "2024:05:10 14:22:30"
    assert meta["geolocation"]["matched"] is True
    assert meta["geolocation"]["city"] == "London"
    assert meta["software_hint"] is not None
    assert "does not prove manipulation" in meta["software_hint"]

    # Stored safe display copy must have EXIF stripped.
    stored_file = next(Path(test_settings.upload_dir).iterdir())
    stored_exif = extract_exif_from_bytes(stored_file.read_bytes())
    assert stored_exif["available"] is False


def test_offline_reverse_geocode() -> None:
    nyc = reverse_geocode_offline(40.7128, -74.0060)
    assert nyc["matched"] is True
    assert nyc["city"] == "New York"

    ocean = reverse_geocode_offline(0.0, -30.0)
    assert ocean["matched"] is False

    invalid = reverse_geocode_offline(123.0, 0.0)
    assert invalid["matched"] is False


def test_vision_endpoint_development_mode_marks_unavailable_items(
    client: TestClient,
) -> None:
    _register_and_login(client)
    up = client.post(
        "/api/verify/upload",
        files={"file": ("scene.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    image_id = up.json()["image_id"]

    resp = client.post(f"/api/images/{image_id}/vision")
    assert resp.status_code == 200
    body = resp.json()
    assert body["vision"]["available"] is False
    assert body["vision"]["mode"] == "DEVELOPMENT"
    assert "Earlier appearances of this image were not checked." in body["limitations"]


class _FakeVisionProvider:
    def analyze_image(self, *, image_bytes: bytes, mime_type: str) -> dict[str, Any]:
        assert image_bytes and mime_type == "image/png"
        return {
            "objects": ["bridge", "river"],
            "landmarks": ["Tower Bridge"],
            "ocr_text": "OPEN 9-5",
            "scene": "Daytime riverside scene",
            "manipulation_hints": [],
            "provider": "fake-vision",
            "available": True,
            "observation_note": "Fake test observation.",
        }


class _FakeReverseImageProvider:
    def find_earlier_appearances(
        self, *, image_bytes: bytes, mime_type: str
    ) -> list[dict[str, Any]]:
        assert image_bytes and mime_type == "image/png"
        return [
            {
                "url": "https://example.org/archive/bridge",
                "title": "Earlier archive post",
                "date": None,
            }
        ]


def test_vision_service_with_fakes_persists_results(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    user_id = _register_and_login(client, "fake@example.com")
    up = client.post(
        "/api/verify/upload",
        files={"file": ("scene.png", _make_image_bytes("PNG"), "image/png")},
    )
    image_id = up.json()["image_id"]
    user = db_session.get(User, user_id)
    assert user is not None

    result = run_image_vision_analysis(
        db=db_session,
        user=user,
        image_id=image_id,
        settings=test_settings,
        vision_provider=_FakeVisionProvider(),
        reverse_image_provider=_FakeReverseImageProvider(),
    )
    assert result["vision"]["available"] is True
    assert result["vision"]["mode"] == "LIVE"
    assert result["vision"]["landmarks"] == ["Tower Bridge"]
    assert result["vision"]["ocr_text"] == "OPEN 9-5"
    assert len(result["vision"]["earlier_appearances"]) == 1
    assert result["limitations"] == []


class _FailingVisionProvider:
    def analyze_image(self, *, image_bytes: bytes, mime_type: str) -> dict[str, Any]:
        raise ProviderError("fake", "upstream error")


def test_vision_service_surfaces_provider_failure(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    user_id = _register_and_login(client, "fail@example.com")
    up = client.post(
        "/api/verify/upload",
        files={"file": ("scene.png", _make_image_bytes("PNG"), "image/png")},
    )
    image_id = up.json()["image_id"]
    user = db_session.get(User, user_id)
    assert user is not None

    with pytest.raises(Exception) as exc_info:
        run_image_vision_analysis(
            db=db_session,
            user=user,
            image_id=image_id,
            settings=test_settings,
            vision_provider=_FailingVisionProvider(),
        )
    assert "VISION_PROVIDER_ERROR" in str(getattr(exc_info.value, "code", ""))
