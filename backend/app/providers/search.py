"""Web search provider adapters (Tavily default, DuckDuckGo fallback, optional Google CSE).

Bing Search API is intentionally not used (retired).
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import Settings
from app.providers.errors import ProviderError
from app.providers.interfaces import SearchProvider


def _is_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def _publisher_from_url(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
        return host.removeprefix("www.").lower()
    except Exception:
        return ""


class TavilySearchProvider(SearchProvider):
    """Tavily web search adapter."""

    def __init__(self, *, api_key: str, timeout_seconds: float = 15.0) -> None:
        self._api_key = api_key
        self._timeout = timeout_seconds

    def search(self, query: str, *, max_results: int = 5) -> list[dict[str, Any]]:
        payload = {
            "api_key": self._api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",
            "include_answer": False,
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post("https://api.tavily.com/search", json=payload)
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderError("tavily", "Search provider request failed.") from exc

        results: list[dict[str, Any]] = []
        for item in (body.get("results") or [])[:max_results]:
            url = str(item.get("url") or "").strip()
            if not _is_http_url(url):
                continue
            results.append(
                {
                    "title": str(item.get("title") or url).strip()[:400],
                    "url": url,
                    "publisher": _publisher_from_url(url),
                    "published_at": item.get("published_date") or None,
                    "snippet": str(item.get("content") or "").strip()[:1000],
                }
            )
        return results


class DuckDuckGoSearchProvider(SearchProvider):
    """Fallback search via the unofficial ddgs library (backend='duckduckgo').

    May be rate limited or break unexpectedly; failures raise ProviderError.
    """

    def search(self, query: str, *, max_results: int = 5) -> list[dict[str, Any]]:
        try:
            from ddgs import DDGS
        except ImportError as exc:
            raise ProviderError("duckduckgo", "ddgs library is not installed.") from exc

        try:
            with DDGS() as ddgs:
                raw_results = list(
                    ddgs.text(query, backend="duckduckgo", max_results=max_results)
                )
        except Exception as exc:
            raise ProviderError(
                "duckduckgo", "DuckDuckGo search failed or was rate limited."
            ) from exc

        results: list[dict[str, Any]] = []
        for item in raw_results[:max_results]:
            url = str(item.get("href") or item.get("url") or "").strip()
            if not _is_http_url(url):
                continue
            results.append(
                {
                    "title": str(item.get("title") or url).strip()[:400],
                    "url": url,
                    "publisher": _publisher_from_url(url),
                    "published_at": None,
                    "snippet": str(item.get("body") or item.get("snippet") or "").strip()[
                        :1000
                    ],
                }
            )
        return results


class GoogleCSESearchProvider(SearchProvider):
    """Optional Google Programmable Search adapter (service ends 1 January 2027)."""

    def __init__(
        self, *, api_key: str, cse_id: str, timeout_seconds: float = 15.0
    ) -> None:
        self._api_key = api_key
        self._cse_id = cse_id
        self._timeout = timeout_seconds

    def search(self, query: str, *, max_results: int = 5) -> list[dict[str, Any]]:
        params = {
            "key": self._api_key,
            "cx": self._cse_id,
            "q": query,
            "num": min(max_results, 10),
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.get(
                    "https://www.googleapis.com/customsearch/v1", params=params
                )
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderError("google_cse", "Google CSE request failed.") from exc

        results: list[dict[str, Any]] = []
        for item in (body.get("items") or [])[:max_results]:
            url = str(item.get("link") or "").strip()
            if not _is_http_url(url):
                continue
            results.append(
                {
                    "title": str(item.get("title") or url).strip()[:400],
                    "url": url,
                    "publisher": _publisher_from_url(url),
                    "published_at": None,
                    "snippet": str(item.get("snippet") or "").strip()[:1000],
                }
            )
        return results


def build_search_provider(settings: Settings) -> SearchProvider | None:
    if settings.search_provider == "duckduckgo":
        return DuckDuckGoSearchProvider()
    if settings.search_provider == "google_cse":
        if settings.search_api_key.strip() and settings.google_cse_id.strip():
            return GoogleCSESearchProvider(
                api_key=settings.search_api_key.strip(),
                cse_id=settings.google_cse_id.strip(),
            )
        return None
    if settings.search_api_key.strip():
        return TavilySearchProvider(api_key=settings.search_api_key.strip())
    return None
