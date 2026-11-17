"""Maya AI Assistant - Abstract base class for LLM services."""

from abc import ABC, abstractmethod
from typing import AsyncGenerator


class BaseLLMService(ABC):
    """Interface for LLM backends. Implement this to swap LLM providers."""

    @abstractmethod
    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
    ) -> AsyncGenerator[dict, None]:
        """
        Stream tokens from the LLM.

        Yields dicts with keys:
            - "token": str — the generated text chunk
            - "done": bool — whether generation is complete
            - "metrics": dict | None — final metrics when done=True

        Args:
            messages: List of {"role": ..., "content": ...} dicts.
            model: Override default model name.
            temperature: Override default temperature.
        """
        ...

    @abstractmethod
    async def check_health(self) -> dict:
        """
        Check if the LLM service is available.

        Returns:
            {"available": bool, "detail": str, "latency_ms": float}
        """
        ...
