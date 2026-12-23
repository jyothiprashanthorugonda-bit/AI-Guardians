"""Structured JSON LLM adapter (Gemini default via google-genai)."""

from __future__ import annotations

import json
import logging
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.providers.errors import ProviderError
from app.providers.interfaces import LLMProvider

logger = logging.getLogger(__name__)

TModel = TypeVar("TModel", bound=BaseModel)


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    return cleaned


class GeminiLLMProvider(LLMProvider):
    """Gemini structured JSON provider configured solely from environment settings."""

    def __init__(self, *, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model

    def generate_json(
        self,
        *,
        system_instruction: str,
        user_content: str,
        response_model: type[TModel],
    ) -> TModel:
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise ProviderError("gemini", "google-genai SDK is not installed.") from exc

        client = genai.Client(api_key=self._api_key)
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=self._model,
                    contents=user_content,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=response_model,
                        temperature=0.1,
                    ),
                )
                parsed = getattr(response, "parsed", None)
                if parsed is not None and isinstance(parsed, response_model):
                    return parsed
                raw_text = _strip_code_fences(getattr(response, "text", None) or "")
                return response_model.model_validate(json.loads(raw_text))
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                last_error = exc
                logger.warning(
                    "Gemini LLM JSON validation failed (attempt %d/2).", attempt + 1
                )
            except Exception as exc:
                raise ProviderError("gemini", "LLM provider request failed.") from exc

        raise ProviderError(
            "gemini", "LLM provider returned invalid structured JSON."
        ) from last_error


class OpenAILLMProvider(LLMProvider):
    """OpenAI structured JSON provider using Chat Completions JSON mode over httpx."""

    def __init__(
        self, *, api_key: str, model: str, timeout_seconds: float = 30.0
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds

    def generate_json(
        self,
        *,
        system_instruction: str,
        user_content: str,
        response_model: type[TModel],
    ) -> TModel:
        schema_hint = json.dumps(response_model.model_json_schema())
        payload = {
            "model": self._model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"{system_instruction}\n\n"
                        f"Return ONLY a JSON object conforming to this JSON Schema:\n{schema_hint}"
                    ),
                },
                {"role": "user", "content": user_content},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        last_error: Exception | None = None

        with httpx.Client(timeout=self._timeout) as client:
            for attempt in range(2):
                try:
                    resp = client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    resp.raise_for_status()
                    raw_text = _strip_code_fences(
                        resp.json()["choices"][0]["message"]["content"]
                    )
                    return response_model.model_validate(json.loads(raw_text))
                except (json.JSONDecodeError, ValidationError, KeyError, IndexError, ValueError) as exc:
                    last_error = exc
                    logger.warning(
                        "OpenAI LLM JSON validation failed (attempt %d/2).", attempt + 1
                    )
                except httpx.HTTPError as exc:
                    raise ProviderError("openai", "LLM provider request failed.") from exc

        raise ProviderError(
            "openai", "LLM provider returned invalid structured JSON."
        ) from last_error


def build_llm_provider(settings: Settings) -> LLMProvider | None:
    if settings.llm_provider == "openai":
        if settings.openai_api_key.strip():
            return OpenAILLMProvider(
                api_key=settings.openai_api_key.strip(),
                model=settings.openai_llm_model.strip(),
            )
        return None
    if settings.llm_api_key.strip():
        return GeminiLLMProvider(
            api_key=settings.llm_api_key.strip(),
            model=settings.llm_model.strip(),
        )
    return None
