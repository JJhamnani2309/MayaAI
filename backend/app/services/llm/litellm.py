"""Maya AI Assistant - Universal LLM service using LiteLLM."""

import time
import logging
from typing import Any, AsyncGenerator

import litellm
from litellm import acompletion

from app.core.config import settings
from app.services.llm.base import BaseLLMService, ToolCallingUnsupported

logger = logging.getLogger(__name__)

# Suppress LiteLLM's verbose logging
litellm.suppress_debug_info = True
litellm.set_verbose = False


class LiteLLMService(BaseLLMService):
    """
    Universal LLM service supporting 100+ providers via LiteLLM.

    Automatically detects provider from model name:
    - "gpt-4" → OpenAI
    - "claude-3-5-sonnet-20241022" → Anthropic
    - "gemini-pro" → Google
    - "command-r-plus" → Cohere
    - "groq" → Groq (requires custom_llm_provider)
    - etc.
    """

    def __init__(self, api_key: str, model: str, provider: str | None = None) -> None:
        if not api_key:
            raise ValueError("API key is required for cloud LLM service")
        if not model:
            raise ValueError("Model name is required")

        self._api_key = api_key
        self._default_model = model
        self._provider = provider
        self._default_temperature = settings.ollama_temperature

        logger.info(
            "LiteLLMService initialized — provider=%s, model=%s, temp=%.2f",
            self._provider or "auto-detect",
            self._default_model,
            self._default_temperature,
        )

    async def generate_stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float | None = None,
        think: bool = True,
    ) -> AsyncGenerator[dict, None]:
        """Stream tokens from any LLM provider via LiteLLM."""
        model = model or self._default_model
        temperature = temperature if temperature is not None else self._default_temperature

        # Note: 'think' parameter is accepted for API compatibility but only used by Ollama/Qwen models
        # Most cloud providers don't support this parameter, so we ignore it here

        # Log the last user message for visibility
        last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")

        logger.info(
            "LiteLLM request — model=%s, messages=%d, temp=%.2f",
            model, len(messages), temperature,
        )
        if last_user_msg:
            logger.info("📥 User message: %s", last_user_msg[:200] + ("..." if len(last_user_msg) > 200 else ""))

        t_start = time.perf_counter()
        first_token_time: float | None = None
        token_count = 0
        full_response = ""

        try:
            # LiteLLM automatically detects provider from model name
            # For providers like Groq, we explicitly pass custom_llm_provider
            completion_params = {
                "model": model,
                "messages": messages,
                "api_key": self._api_key,
                "temperature": temperature,
                "stream": True,
            }

            # Add custom_llm_provider if provider is explicitly set
            if self._provider:
                completion_params["custom_llm_provider"] = self._provider

            response = await acompletion(**completion_params)

            async for chunk in response:
                # LiteLLM normalizes all provider responses to OpenAI format
                if not chunk.choices or len(chunk.choices) == 0:
                    continue

                delta = chunk.choices[0].delta
                token_text = getattr(delta, 'content', None) or ""

                if not token_text:
                    continue

                token_count += 1
                full_response += token_text

                if first_token_time is None:
                    first_token_time = time.perf_counter()
                    ttft_ms = (first_token_time - t_start) * 1000
                    logger.info("LiteLLM first token in %.1f ms", ttft_ms)

                finish_reason = chunk.choices[0].finish_reason

                if finish_reason:
                    total_ms = (time.perf_counter() - t_start) * 1000
                    gen_time = time.perf_counter() - (first_token_time or t_start)
                    tps = token_count / gen_time if gen_time > 0 else 0

                    logger.info(
                        "LiteLLM complete — model=%s, tokens=%d, total=%.1f ms, tps=%.1f",
                        model, token_count, total_ms, tps,
                    )
                    logger.info("📤 Assistant response: %s", full_response[:200] + ("..." if len(full_response) > 200 else ""))

                    yield {
                        "token": token_text,
                        "done": True,
                        "metrics": {
                            "llm_first_token_ms": round(ttft_ms, 1) if first_token_time else None,
                            "llm_tokens_per_sec": round(tps, 1),
                            "llm_total_ms": round(total_ms, 1),
                            "token_count": token_count,
                        },
                    }
                else:
                    yield {"token": token_text, "done": False, "metrics": None}

        except Exception as e:
            logger.error("LiteLLM generation failed (model=%s): %s", model, e)
            raise RuntimeError(f"LLM generation failed: {e}") from e

    async def generate_stream_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        model: str | None = None,
        temperature: float | None = None,
        think: bool = True,
    ) -> AsyncGenerator[dict, None]:
        """Stream OpenAI-compatible LiteLLM tool calls, assembling fragments by index."""
        model = model or self._default_model
        temperature = temperature if temperature is not None else self._default_temperature
        params = {
            "model": model,
            "messages": messages,
            "api_key": self._api_key,
            "temperature": temperature,
            "stream": True,
            "tools": tools,
            "tool_choice": "auto",
        }
        if self._provider:
            params["custom_llm_provider"] = self._provider

        started = time.perf_counter()
        full_text = ""
        token_count = 0
        calls: dict[int, dict] = {}
        try:
            response = await acompletion(**params)
            async for chunk in response:
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                delta = choice.delta
                content = getattr(delta, "content", None) or ""
                if content:
                    token_count += 1
                    full_text += content
                    yield {"token": content, "done": False, "metrics": None}
                for part in getattr(delta, "tool_calls", None) or []:
                    index = getattr(part, "index", None)
                    if index is None:
                        index = len(calls)
                    state = calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
                    call_id = getattr(part, "id", None)
                    if call_id:
                        state["id"] = call_id
                    function = getattr(part, "function", None)
                    if function is not None:
                        name_fragment = getattr(function, "name", None)
                        if name_fragment:
                            state["name"] += name_fragment
                        args_fragment = getattr(function, "arguments", None)
                        if args_fragment:
                            state["arguments"] += args_fragment

            total_ms = (time.perf_counter() - started) * 1000
            normalized = []
            for index, call in sorted(calls.items()):
                normalized.append(call | {"id": call["id"] or f"litellm-call-{index}"})
            yield {
                "token": "",
                "done": True,
                "assistant_content": full_text,
                "tool_calls": normalized,
                "metrics": {"llm_total_ms": round(total_ms, 1), "token_count": token_count},
            }
        except Exception as exc:
            lowered = str(exc).lower()
            unsupported = "tool" in lowered and any(
                phrase in lowered
                for phrase in ("not support", "unsupported", "does not support", "function calling is not", "tool_choice")
            ) or ("unexpected keyword argument" in lowered and "tool" in lowered)
            if unsupported:
                raise ToolCallingUnsupported(str(exc)) from exc
            logger.error("LiteLLM tool-enabled generation failed (model=%s): %s", model, exc)
            raise RuntimeError(f"LiteLLM tool-enabled generation failed: {exc}") from exc

    async def check_health(self) -> dict:
        """Check LLM API connectivity via a minimal request."""
        t_start = time.perf_counter()
        try:
            # Make a minimal non-streaming request
            completion_params = {
                "model": self._default_model,
                "messages": [{"role": "user", "content": "Hi"}],
                "api_key": self._api_key,
                "max_tokens": 1,
                "stream": False,
            }

            # Add custom_llm_provider if provider is explicitly set
            if self._provider:
                completion_params["custom_llm_provider"] = self._provider

            response = await acompletion(**completion_params)

            latency_ms = (time.perf_counter() - t_start) * 1000

            return {
                "available": True,
                "detail": f"LiteLLM connected. Model: {self._default_model}",
                "latency_ms": round(latency_ms, 1),
            }

        except Exception as e:
            latency_ms = (time.perf_counter() - t_start) * 1000
            logger.error("LiteLLM health check failed: %s", e)
            return {
                "available": False,
                "detail": f"LLM API unreachable: {e}",
                "latency_ms": round(latency_ms, 1),
            }
