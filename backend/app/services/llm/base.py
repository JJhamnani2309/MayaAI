"""Maya AI Assistant - Abstract base class for LLM services."""

from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator


class ToolCallingUnsupported(RuntimeError):
    """Raised when the selected model/provider cannot accept function tools."""


class BaseLLMService(ABC):
    """Interface for LLM backends. Implement this to swap LLM providers."""

    @abstractmethod
    async def generate_stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float | None = None,
        think: bool = True,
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

    async def generate_stream_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None = None,
        temperature: float | None = None,
        think: bool = True,
    ) -> AsyncGenerator[dict, None]:
        """Stream text and, when supported, normalized function calls.

        Tool-call results use ``{"id", "name", "arguments"}``. Providers
        without native tool support raise ToolCallingUnsupported so callers can
        make an explicit current-context-only fallback.
        """
        raise ToolCallingUnsupported("The selected LLM provider does not support tool calling")
        yield  # Make this method an async generator for a stable interface.

    @abstractmethod
    async def check_health(self) -> dict:
        """
        Check if the LLM service is available.

        Returns:
            {"available": bool, "detail": str, "latency_ms": float}
        """
        ...
