"""Maya AI Assistant - Ollama LLM service implementation."""

import time
import logging
import json
from typing import Any, AsyncGenerator

import ollama as ollama_sdk
from ollama import AsyncClient, ResponseError

from app.core.config import settings
from app.services.llm.base import BaseLLMService

logger = logging.getLogger(__name__)


class OllamaLLMService(BaseLLMService):
    """LLM service backed by a local Ollama instance."""

    def __init__(self) -> None:
        self._client = AsyncClient(host=settings.ollama_base_url)
        self._default_model = settings.ollama_model
        self._default_temperature = settings.ollama_temperature
        self._context_length = settings.ollama_context_length
        logger.info(
            "OllamaLLMService initialized — model=%s, ctx=%d, temp=%.2f, host=%s",
            self._default_model,
            self._context_length,
            self._default_temperature,
            settings.ollama_base_url,
        )

    async def generate_stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float | None = None,
        think: bool = True,
    ) -> AsyncGenerator[dict, None]:
        """Stream tokens from Ollama's chat API."""
        model = model or self._default_model
        temperature = temperature if temperature is not None else self._default_temperature

        # Log the last user message for visibility
        last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")

        logger.info(
            "LLM request — model=%s, messages=%d, temp=%.2f",
            model, len(messages), temperature,
        )
        if last_user_msg:
            logger.info("📥 User message: %s", last_user_msg[:200] + ("..." if len(last_user_msg) > 200 else ""))

        t_start = time.perf_counter()
        first_token_time: float | None = None
        token_count = 0
        full_response = ""

        try:
            # Build options dictionary
            options = {
                "num_ctx": self._context_length,
                "temperature": temperature,
            }

            # Prepare chat parameters
            chat_params = {
                "model": model,
                "messages": messages,
                "stream": True,
                "options": options,
            }

            # Add think parameter for Qwen models
            # Try multiple parameter names to ensure compatibility
            if "qwen" in model.lower():
                # Ollama/Qwen might use different parameter names
                chat_params["options"]["think"] = think
                chat_params["options"]["enable_thinking"] = think
                logger.info("Think mode for %s: %s (both 'think' and 'enable_thinking' params set)",
                           model, "enabled" if think else "disabled")
                logger.debug("Options being sent: %s", chat_params["options"])

            stream = await self._client.chat(**chat_params)

            async for chunk in stream:
                token_text = chunk.message.content or ""
                if not token_text:
                    continue

                token_count += 1
                full_response += token_text

                if first_token_time is None:
                    first_token_time = time.perf_counter()
                    ttft_ms = (first_token_time - t_start) * 1000
                    logger.info("LLM first token in %.1f ms", ttft_ms)

                done = chunk.get("done", False)

                if done:
                    total_ms = (time.perf_counter() - t_start) * 1000
                    gen_time = time.perf_counter() - (first_token_time or t_start)
                    tps = token_count / gen_time if gen_time > 0 else 0

                    logger.info(
                        "LLM complete — tokens=%d, total=%.1f ms, tps=%.1f",
                        token_count, total_ms, tps,
                    )
                    # Log the full assistant response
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

            # If loop ended without done flag, emit final
            if token_count > 0 and not full_response.endswith(""):
                total_ms = (time.perf_counter() - t_start) * 1000
                gen_time = time.perf_counter() - (first_token_time or t_start)
                tps = token_count / gen_time if gen_time > 0 else 0
                ttft_ms = ((first_token_time - t_start) * 1000) if first_token_time else None

                yield {
                    "token": "",
                    "done": True,
                    "metrics": {
                        "llm_first_token_ms": round(ttft_ms, 1) if ttft_ms else None,
                        "llm_tokens_per_sec": round(tps, 1),
                        "llm_total_ms": round(total_ms, 1),
                        "token_count": token_count,
                    },
                }

        except ResponseError as e:
            logger.error("Ollama API error: %s", e)
            raise RuntimeError(f"Ollama error: {e}") from e
        except Exception as e:
            logger.error("LLM generation failed: %s", e)
            raise RuntimeError(f"LLM generation failed: {e}") from e

    @staticmethod
    def _tool_messages(messages: list[dict]) -> list[dict]:
        """Translate the common OpenAI-shaped tool transcript to Ollama's schema."""
        prepared = []
        for message in messages:
            item = dict(message)
            if item.get("role") == "tool":
                item["tool_name"] = item.pop("name", item.get("tool_name", "search_memory"))
                item.pop("tool_call_id", None)
            elif item.get("role") == "assistant" and item.get("tool_calls"):
                ollama_calls = []
                for call in item["tool_calls"]:
                    function = call.get("function", {})
                    arguments = function.get("arguments", {})
                    if isinstance(arguments, str):
                        try:
                            arguments = json.loads(arguments)
                        except json.JSONDecodeError:
                            arguments = {}
                    ollama_calls.append({"function": {"name": function.get("name", ""), "arguments": arguments}})
                item["tool_calls"] = ollama_calls
            prepared.append(item)
        return prepared

    async def generate_stream_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        model: str | None = None,
        temperature: float | None = None,
        think: bool = True,
    ) -> AsyncGenerator[dict, None]:
        """Use Ollama's native streamed tool API and assemble any call fragments."""
        from app.services.llm.base import ToolCallingUnsupported

        model = model or self._default_model
        temperature = temperature if temperature is not None else self._default_temperature
        options = {"num_ctx": self._context_length, "temperature": temperature}
        if "qwen" in model.lower():
            options["think"] = think
            options["enable_thinking"] = think
        params = {
            "model": model,
            "messages": self._tool_messages(messages),
            "tools": tools,
            "stream": True,
            "options": options,
        }
        started = time.perf_counter()
        token_count = 0
        full_text = ""
        calls: dict[int, dict] = {}
        try:
            stream = await self._client.chat(**params)
            async for chunk in stream:
                content = chunk.message.content or ""
                if content:
                    token_count += 1
                    full_text += content
                    yield {"token": content, "done": False, "metrics": None}
                for index, call in enumerate(chunk.message.tool_calls or []):
                    function = call.function
                    state = calls.setdefault(index, {"id": f"ollama-call-{index}", "name": "", "arguments": {}})
                    if function.name:
                        state["name"] = function.name
                    incoming = function.arguments or {}
                    if isinstance(incoming, dict):
                        state["arguments"].update(incoming)
                    elif isinstance(incoming, str):
                        state["arguments"] = str(state.get("arguments", "")) + incoming

            total_ms = (time.perf_counter() - started) * 1000
            yield {
                "token": "",
                "done": True,
                "assistant_content": full_text,
                "tool_calls": list(calls.values()),
                "metrics": {"llm_total_ms": round(total_ms, 1), "token_count": token_count},
            }
        except ResponseError as exc:
            detail = str(exc)
            lowered = detail.lower()
            if "tool" in lowered and any(word in lowered for word in ("not support", "unsupported", "function calling", "doesn't support")):
                raise ToolCallingUnsupported(detail) from exc
            raise RuntimeError(f"Ollama tool request failed: {detail}") from exc
        except ToolCallingUnsupported:
            raise
        except TypeError as exc:
            if "tool" in str(exc).lower():
                raise ToolCallingUnsupported(str(exc)) from exc
            raise RuntimeError(f"Ollama tool-enabled generation failed: {exc}") from exc
        except Exception as exc:
            logger.exception("Ollama tool-enabled generation failed")
            raise RuntimeError(f"Ollama tool-enabled generation failed: {exc}") from exc

    async def check_health(self) -> dict:
        """Check Ollama connectivity and model availability."""
        t_start = time.perf_counter()
        try:
            models_response = await self._client.list()
            latency_ms = (time.perf_counter() - t_start) * 1000

            available_models = [m.model for m in models_response.models]
            model_found = any(
                self._default_model in m for m in available_models
            )

            if model_found:
                return {
                    "available": True,
                    "detail": f"Model '{self._default_model}' ready. Models: {available_models}",
                    "latency_ms": round(latency_ms, 1),
                }
            else:
                return {
                    "available": False,
                    "detail": f"Model '{self._default_model}' not found. Available: {available_models}",
                    "latency_ms": round(latency_ms, 1),
                }

        except Exception as e:
            latency_ms = (time.perf_counter() - t_start) * 1000
            logger.error("Ollama health check failed: %s", e)
            return {
                "available": False,
                "detail": f"Ollama unreachable: {e}",
                "latency_ms": round(latency_ms, 1),
            }
