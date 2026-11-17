"""Maya AI Assistant - LLM service factory for dynamic provider selection."""

import logging

from app.services.llm.base import BaseLLMService
from app.services.llm.ollama import OllamaLLMService

logger = logging.getLogger(__name__)


def create_llm_service(
    provider: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
) -> BaseLLMService:
    """
    Create an LLM service instance.

    For local models, uses Ollama. For cloud models, uses LiteLLM which supports
    100+ providers including OpenAI, Anthropic, Google, Cohere, Mistral, and more.

    LiteLLM automatically detects the provider from the model name:
    - "gpt-4", "gpt-3.5-turbo" → OpenAI
    - "claude-3-5-sonnet-20241022" → Anthropic
    - "gemini-pro", "gemini-1.5-pro" → Google
    - "command-r-plus" → Cohere
    - "mistral-large-latest" → Mistral
    - And 100+ more providers!

    Args:
        provider: 'ollama' for local, anything else uses LiteLLM for cloud.
        api_key: API key for cloud providers. Required for non-Ollama.
        model: Model name (e.g., "gpt-4", "claude-3-5-sonnet-20241022").

    Returns:
        An instance of BaseLLMService.

    Raises:
        ValueError: If required credentials are missing or LiteLLM is not installed.
    """
    provider = (provider or "ollama").lower()

    logger.info("Creating LLM service — provider=%s, model=%s", provider, model or "default")

    # Local Ollama
    if provider == "ollama":
        return OllamaLLMService()

    # Cloud providers via LiteLLM (supports 100+ providers)
    else:
        if not model:
            raise ValueError("Model name is required for cloud providers")

        try:
            from app.services.llm.litellm import LiteLLMService
            return LiteLLMService(api_key=api_key or "", model=model, provider=provider)
        except ImportError as e:
            logger.error("LiteLLM not installed: %s", e)
            raise ValueError(
                "Cloud providers require 'litellm' package. "
                "Install with: pip install litellm"
            ) from e
