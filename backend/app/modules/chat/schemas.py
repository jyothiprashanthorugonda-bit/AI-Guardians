"""Pydantic v2 schemas for the authenticated OpenAI dashboard chatbot."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatHistoryMessage(BaseModel):
    # Strictly disallow client-supplied "system" role messages.
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1500)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatHistoryMessage] = Field(default_factory=list, max_length=10)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be blank.")
        return cleaned


class ChatResponse(BaseModel):
    reply: str
    mode: Literal["LIVE", "DEVELOPMENT", "LOCAL"]
    model: str | None = None
    limitations: list[str] = Field(default_factory=list)
