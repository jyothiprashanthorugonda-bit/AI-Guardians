"""Provider Protocols. Real adapters and test fakes both implement these contracts.

Test fakes are strictly confined to tests/ and never imported at runtime.
"""

from __future__ import annotations

from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

TModel = TypeVar("TModel", bound=BaseModel)


class LLMProvider(Protocol):
    """Structured JSON generation provider (e.g. Gemini)."""

    def generate_json(
        self,
        *,
        system_instruction: str,
        user_content: str,
        response_model: type[TModel],
    ) -> TModel: ...


class VisionProvider(Protocol):
    """Image understanding and OCR provider (Gemini, OpenAI, or Google Cloud Vision)."""

    def analyze_image(
        self,
        *,
        image_bytes: bytes,
        mime_type: str,
    ) -> dict[str, Any]: ...


class SearchProvider(Protocol):
    """Web search provider (Tavily, DuckDuckGo fallback, or optional Google CSE)."""

    def search(self, query: str, *, max_results: int = 5) -> list[dict[str, Any]]: ...


class ReverseImageProvider(Protocol):
    """Optional reverse image search adapter (e.g. Google Cloud Vision Web Detection)."""

    def find_earlier_appearances(
        self, *, image_bytes: bytes, mime_type: str
    ) -> list[dict[str, Any]]: ...
