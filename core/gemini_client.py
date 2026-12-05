"""Google Gemini API client built on the official google-genai SDK."""

from __future__ import annotations

import json
from typing import Any, Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from core.llm_provider import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMModelUnavailableError,
    LLMProvider,
    LLMRateLimitError,
    LLMResponseFormatError,
)
from utils.config import AppConfig, RECOMMENDED_FLASH_MODELS, get_config
from utils.helpers import extract_json_block, sanitize_error_message


class GeminiClient(LLMProvider):
    """Modular Google Gemini implementation of LLMProvider using google-genai."""

    provider_name = "Google Gemini"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        config: Optional[AppConfig] = None,
    ) -> None:
        cfg = config or get_config()
        self._api_key = (api_key if api_key is not None else cfg.gemini_api_key).strip()
        self._model = (model if model is not None else cfg.gemini_model).strip() or "gemini-3.5-flash-lite"
        self._client: Optional[genai.Client] = None

    @property
    def model_name(self) -> str:
        return self._model

    def set_model(self, model: str) -> None:
        """Update active Gemini model identifier."""
        cleaned = model.strip()
        if cleaned:
            self._model = cleaned

    def is_configured(self) -> bool:
        return self._api_key.lower() not in {"", "your_gemini_api_key_here", "none", "null"}

    def _get_client(self) -> genai.Client:
        if not self.is_configured():
            raise LLMConfigurationError(
                "Gemini API key is not configured. Add GEMINI_API_KEY to your .env file."
            )
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def _translate_api_error(self, exc: Exception) -> LLMError:
        """Map google-genai SDK exceptions into user-friendly, secret-safe LLMErrors."""
        safe_msg = sanitize_error_message(str(exc), self._api_key)
        lower_msg = safe_msg.lower()

        status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)

        if status_code in (401, 403) or (
            any(
                tok in lower_msg
                for tok in ("api key not valid", "api_key_invalid", "permission_denied", "unauthenticated")
            )
            and "model" not in lower_msg
        ):
            return LLMAuthenticationError(
                "Authentication failed with Google Gemini API. Please verify your GEMINI_API_KEY in .env."
            )

        if status_code == 429 or any(
            tok in lower_msg for tok in ("resource_exhausted", "quota", "rate limit", "429")
        ):
            return LLMRateLimitError(
                "Gemini API rate limit or quota reached. Wait a moment and retry, or switch to a lighter Flash model in Settings."
            )

        if status_code == 404 or any(
            tok in lower_msg for tok in ("not found", "not supported", "no longer available", "unavailable")
        ):
            return LLMModelUnavailableError(
                f"Model '{self._model}' is unavailable for this API account. Try selecting another Gemini Flash model in Settings."
            )

        if any(
            tok in lower_msg
            for tok in ("nodename nor servname", "name resolution", "connectionerror", "connecterror", "timed out")
        ):
            return LLMError(
                f"Network error connecting to Google Gemini API: {safe_msg}. Check internet access and restart the app outside any network-restricted sandbox."
            )

        return LLMError(f"Gemini API request failed: {safe_msg}")

    def generate_text(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
        json_mode: bool = False,
    ) -> str:
        """Generate text from Gemini Flash safely with structured error handling."""
        client = self._get_client()
        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "thinking_config": types.ThinkingConfig(thinking_budget=0),
        }
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        gen_config = types.GenerateContentConfig(**config_kwargs)

        try:
            response = client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=gen_config,
            )
        except genai_errors.APIError as exc:
            err_lower = str(exc).lower()
            status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            if "thinking_config" in config_kwargs and (
                "thinking" in err_lower or status_code == 400
            ):
                config_kwargs.pop("thinking_config", None)
                try:
                    response = client.models.generate_content(
                        model=self._model,
                        contents=prompt,
                        config=types.GenerateContentConfig(**config_kwargs),
                    )
                except Exception as retry_exc:
                    raise self._translate_api_error(retry_exc) from retry_exc
            elif (
                status_code == 429 or "resource_exhausted" in err_lower or "quota" in err_lower
            ) and self._model not in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
                # Automatic fallback to lighter Flash models with higher free-tier quota
                last_exc: Exception = exc
                for fallback_model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
                    try:
                        response = client.models.generate_content(
                            model=fallback_model,
                            contents=prompt,
                            config=gen_config,
                        )
                        self._model = fallback_model
                        break
                    except Exception as fb_exc:
                        last_exc = fb_exc
                else:
                    raise self._translate_api_error(last_exc) from last_exc
            else:
                raise self._translate_api_error(exc) from exc
        except Exception as exc:
            raise self._translate_api_error(exc) from exc

        text = getattr(response, "text", None)
        if not text or not str(text).strip():
            raise LLMResponseFormatError(
                "Gemini returned an empty response. Please rephrase your question and try again."
            )
        return str(text).strip()

    def generate_json(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """Request JSON output from Gemini and validate its structure."""
        raw_text = self.generate_text(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=temperature,
            json_mode=True,
        )
        json_str = extract_json_block(raw_text)
        try:
            parsed = json.loads(json_str)
        except json.JSONDecodeError as exc:
            raise LLMResponseFormatError(
                f"Received malformed JSON from AI model: {exc.msg}"
            ) from exc

        if not isinstance(parsed, dict):
            raise LLMResponseFormatError(
                "Expected a JSON object from the AI model, but received a different structure."
            )
        return parsed

    def test_connection(self) -> tuple[bool, str]:
        """Verify Gemini API key and model accessibility without leaking secrets."""
        if not self.is_configured():
            return (
                False,
                "GEMINI_API_KEY is not configured. Copy .env.example to .env and add your key.",
            )
        try:
            reply = self.generate_text(
                prompt="Respond with exactly the word OK.",
                temperature=0.0,
                json_mode=False,
            )
            return True, f"Connected to {self._model} (response: {reply[:24]})"
        except LLMError as exc:
            return False, str(exc)
        except Exception as exc:
            return False, sanitize_error_message(f"Connection test failed: {exc}", self._api_key)

    def list_available_models(self) -> list[str]:
        """List Flash-capable Gemini models available to the configured account."""
        if not self.is_configured():
            return list(RECOMMENDED_FLASH_MODELS)
        try:
            client = self._get_client()
            discovered: list[str] = []
            for model_obj in client.models.list():
                name = getattr(model_obj, "name", "") or ""
                short_name = name.replace("models/", "")
                actions = getattr(model_obj, "supported_actions", None) or []
                if (
                    "flash" in short_name.lower()
                    and "image" not in short_name.lower()
                    and not short_name.startswith(("gemini-2.0", "gemini-2.5"))
                    and (not actions or "generateContent" in actions)
                ):
                    discovered.append(short_name)
            return discovered or list(RECOMMENDED_FLASH_MODELS)
        except Exception:
            return list(RECOMMENDED_FLASH_MODELS)
