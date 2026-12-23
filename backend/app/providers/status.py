"""Report provider configuration readiness without exposing credentials."""

from __future__ import annotations

from app.core.config import Settings


def get_provider_status(settings: Settings) -> dict[str, str]:
    if settings.llm_provider == "openai":
        llm_ready = bool(settings.openai_api_key.strip())
    else:
        llm_ready = bool(settings.llm_api_key.strip())

    if settings.search_provider == "duckduckgo":
        search_ready = True
    elif settings.search_provider == "google_cse":
        search_ready = bool(
            settings.search_api_key.strip() and settings.google_cse_id.strip()
        )
    else:
        search_ready = bool(settings.search_api_key.strip())

    reverse_ready = bool(
        settings.reverse_image_provider.strip()
        and settings.google_cloud_vision_api_key.strip()
    )

    return {
        "llm": "configured" if llm_ready else "not_configured",
        "search": "configured" if search_ready else "not_configured",
        "reverse_image": "configured" if reverse_ready else "not_configured",
    }
