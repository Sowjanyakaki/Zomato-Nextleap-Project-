"""LLM clients with Groq as the primary provider."""

import logging
import time
from abc import ABC, abstractmethod

from app.config import (
    GROQ_API_KEY,
    GROQ_MODEL,
    LLM_MAX_RETRIES,
    LLM_PROVIDER,
    LLM_RETRY_BASE_SECONDS,
    LLM_TEMPERATURE,
    LLM_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Raised when the LLM provider fails after retries."""


class LLMClient(ABC):
    """Abstract LLM interface."""

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """Return raw text completion from the model."""


class GroqLLMClient(LLMClient):
    """Groq chat completions (https://console.groq.com)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_retries: int | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self._api_key = api_key or GROQ_API_KEY
        self._model = model or GROQ_MODEL
        self._max_retries = max_retries if max_retries is not None else LLM_MAX_RETRIES
        self._timeout = timeout_seconds if timeout_seconds is not None else LLM_TIMEOUT_SECONDS

        if not self._api_key:
            raise LLMError(
                "GROQ_API_KEY is not set. Add it to your .env file. "
                "Get a key at https://console.groq.com/keys"
            )

    def complete(self, system: str, user: str) -> str:
        from groq import Groq

        client = Groq(api_key=self._api_key, timeout=self._timeout)
        last_error: Exception | None = None

        for attempt in range(self._max_retries):
            try:
                response = client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    temperature=LLM_TEMPERATURE,
                    max_tokens=2048,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content
                if not content:
                    raise LLMError("Groq returned empty response")
                return content.strip()
            except Exception as exc:
                last_error = exc
                logger.warning("Groq attempt %d failed: %s", attempt + 1, exc)
                if attempt < self._max_retries - 1:
                    delay = LLM_RETRY_BASE_SECONDS * (2**attempt)
                    time.sleep(delay)

        raise LLMError(f"Groq failed after {self._max_retries} attempts: {last_error}") from last_error


class MockLLMClient(LLMClient):
    """Deterministic client for tests and offline mode (LLM-20)."""

    def __init__(self, response: str | None = None) -> None:
        self._response = response

    def complete(self, system: str, user: str) -> str:
        if self._response is not None:
            return self._response
        return (
            '{"recommendations": [{"restaurant_name": "Italian Bistro", "rank": 1, '
            '"explanation": "Great Italian options for your preferences."}], '
            '"summary": "Top pick based on cuisine match."}'
        )


def create_llm_client(provider: str | None = None) -> LLMClient:
    """Factory: groq | mock."""
    name = (provider or LLM_PROVIDER).lower()
    if name == "mock":
        return MockLLMClient()
    if name == "groq":
        return GroqLLMClient()
    raise LLMError(f"Unsupported LLM_PROVIDER: {name}. Use 'groq' or 'mock'.")
