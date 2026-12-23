"""Exceptions raised by external provider adapters."""

from __future__ import annotations


class ProviderError(Exception):
    """Raised when an external AI, vision, search, or reverse-image provider fails."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(message)
        self.provider = provider
        self.message = message
