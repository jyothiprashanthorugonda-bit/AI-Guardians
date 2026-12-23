"""Safe HTML page fetcher enforcing SSRF checks on every redirect, timeouts, and size cap."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin

import httpx

from app.modules.evidence.url_safety import ResolverFn, UnsafeURLError, validate_safe_url

MAX_FETCH_BYTES = 512 * 1024  # 512 KB cap
MAX_EXTRACTED_CHARS = 12000
MAX_REDIRECTS = 5
_SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "head", "nav", "footer"})


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ARG002
        if tag.lower() in _SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            stripped = data.strip()
            if stripped:
                self._chunks.append(stripped)

    def get_text(self) -> str:
        joined = " ".join(self._chunks)
        return re.sub(r"\s+", " ", joined).strip()[:MAX_EXTRACTED_CHARS]


def extract_readable_text(html_content: str) -> str:
    parser = _TextExtractor()
    try:
        parser.feed(html_content)
        parser.close()
    except Exception:
        return ""
    return parser.get_text()


def fetch_page_text(
    url: str,
    *,
    timeout_seconds: float = 8.0,
    max_bytes: int = MAX_FETCH_BYTES,
    resolver: ResolverFn | None = None,
    transport: httpx.BaseTransport | None = None,
) -> tuple[bool, str, str]:
    """Fetch a web page safely.

    Returns (content_fetched, extracted_text, final_url).
    """
    current_url = url
    headers = {
        "User-Agent": "VeritasAI-Verifier/0.1 (+evidence-check)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.8",
    }

    with httpx.Client(
        timeout=timeout_seconds, follow_redirects=False, transport=transport
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            try:
                validate_safe_url(current_url, resolver=resolver)
            except UnsafeURLError:
                return False, "", current_url

            try:
                with client.stream("GET", current_url, headers=headers) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        location = resp.headers.get("location")
                        if not location:
                            return False, "", current_url
                        current_url = urljoin(current_url, location)
                        continue

                    if resp.status_code != 200:
                        return False, "", current_url

                    content_type = (resp.headers.get("content-type") or "").lower()
                    if not (
                        "text/html" in content_type
                        or "text/plain" in content_type
                        or "application/xhtml+xml" in content_type
                    ):
                        return False, "", current_url

                    total = 0
                    chunks: list[bytes] = []
                    for chunk in resp.iter_bytes():
                        remaining = max_bytes - total
                        if remaining <= 0:
                            break
                        piece = chunk[:remaining]
                        chunks.append(piece)
                        total += len(piece)

                    encoding = resp.encoding or "utf-8"
                    decoded = b"".join(chunks).decode(encoding, errors="replace")
                    if "text/plain" in content_type:
                        text = re.sub(r"\s+", " ", decoded).strip()[:MAX_EXTRACTED_CHARS]
                    else:
                        text = extract_readable_text(decoded)
                    return bool(text), text, current_url
            except httpx.HTTPError:
                return False, "", current_url

    return False, "", current_url
