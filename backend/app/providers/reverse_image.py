"""Optional reverse image search adapter (Google Cloud Vision Web Detection)."""

from __future__ import annotations

import base64
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import Settings
from app.providers.errors import ProviderError
from app.providers.interfaces import ReverseImageProvider

REVERSE_IMAGE_UNAVAILABLE_LIMITATION = (
    "Earlier appearances of this image were not checked."
)


def _is_safe_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


class GoogleCloudVisionWebDetectionProvider(ReverseImageProvider):
    """Google Cloud Vision Web Detection adapter (requires billing-enabled API key)."""

    def __init__(self, *, api_key: str, timeout_seconds: float = 20.0) -> None:
        self._api_key = api_key
        self._timeout = timeout_seconds

    def find_earlier_appearances(
        self, *, image_bytes: bytes, mime_type: str  # noqa: ARG002
    ) -> list[dict[str, Any]]:
        encoded = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "requests": [
                {
                    "image": {"content": encoded},
                    "features": [{"type": "WEB_DETECTION", "maxResults": 10}],
                }
            ]
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(
                    "https://vision.googleapis.com/v1/images:annotate",
                    params={"key": self._api_key},
                    json=payload,
                )
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderError(
                "google_cloud_vision", "Reverse image search request failed."
            ) from exc

        results: list[dict[str, Any]] = []
        responses = body.get("responses") or []
        if not responses:
            return results

        web = responses[0].get("webDetection") or {}
        pages = web.get("pagesWithMatchingImages") or []
        for page in pages[:10]:
            url = str(page.get("url") or "").strip()
            if not _is_safe_http_url(url):
                continue
            title = str(page.get("pageTitle") or url).strip()[:300]
            results.append({"url": url, "title": title, "date": None})
        return results


def build_reverse_image_provider(settings: Settings) -> ReverseImageProvider | None:
    provider_name = settings.reverse_image_provider.strip().lower()
    if provider_name == "google_cloud_vision" and settings.google_cloud_vision_api_key.strip():
        return GoogleCloudVisionWebDetectionProvider(
            api_key=settings.google_cloud_vision_api_key.strip()
        )
    return None
