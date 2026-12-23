"""Source credibility tier classification backed by editable config/source_tiers.json."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_TIERS = {
    "official_domains": ["gov", "gov.uk", "europa.eu", "un.org", "who.int"],
    "trusted_news_domains": ["reuters.com", "apnews.com", "bbc.com"],
}


def load_source_tiers(config_path: str | Path) -> dict[str, list[str]]:
    path = Path(config_path)
    if not path.is_file():
        return DEFAULT_TIERS
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {
            "official_domains": [
                str(d).strip().lower().lstrip(".")
                for d in raw.get("official_domains", [])
                if str(d).strip()
            ],
            "trusted_news_domains": [
                str(d).strip().lower().lstrip(".")
                for d in raw.get("trusted_news_domains", [])
                if str(d).strip()
            ],
        }
    except Exception:
        return DEFAULT_TIERS


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")


def classify_source_tier(url: str, config_path: str | Path) -> str:
    try:
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return "OTHER"
    if not host:
        return "OTHER"

    tiers = load_source_tiers(config_path)
    if any(_host_matches(host, d) for d in tiers["official_domains"]):
        return "OFFICIAL"
    if any(_host_matches(host, d) for d in tiers["trusted_news_domains"]):
        return "TRUSTED_NEWS"
    return "OTHER"
