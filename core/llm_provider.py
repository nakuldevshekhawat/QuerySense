"""Modular LLM provider abstraction so additional AI providers can be plugged in easily."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LLMError(Exception):
    """Base error for LLM provider failures."""


class LLMConfigurationError(LLMError):
    """Raised when required provider credentials or configuration are missing."""


class LLMAuthenticationError(LLMError):
    """Raised when the provider rejects the API key or credentials."""


class LLMRateLimitError(LLMError):
    """Raised when API quota or rate limits are exceeded."""


class LLMModelUnavailableError(LLMError):
    """Raised when the requested model is unavailable or unsupported."""


class LLMResponseFormatError(LLMError):
    """Raised when the model returns malformed or unparseable structured output."""


class LLMProvider(ABC):
    """Abstract base interface for AI text/JSON generation providers."""

    provider_name: str = "AbstractProvider"

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Return the active model identifier."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials are configured."""

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
        json_mode: bool = False,
    ) -> str:
        """Generate a raw text response from the model."""

    @abstractmethod
    def generate_json(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """Generate and parse a JSON object response from the model."""

    @abstractmethod
    def test_connection(self) -> tuple[bool, str]:
        """Test connectivity and authentication with the configured model."""

    @abstractmethod
    def list_available_models(self) -> list[str]:
        """Return available compatible model names."""
