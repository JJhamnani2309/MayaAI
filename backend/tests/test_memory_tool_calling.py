"""Focused tests for conditional persistent-memory retrieval and provider tools."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from starlette.requests import Request

from app.api.chat import chat
from app.schemas.schemas import ChatRequest
from app.services.llm.base import ToolCallingUnsupported
from app.services.llm.memory_tools import generate_with_memory_tools
from app.services.llm.ollama import OllamaLLMService
from app.services.llm.litellm import LiteLLMService


class FakeMemory:
    def __init__(self, relevant: str = "", previous: str = ""):
        self.relevant = relevant
        self.previous = previous
        self.retrieval_queries: list[tuple[str, str]] = []
        self.previous_queries: list[str] = []
        self.recent_calls = 0
        self.index_calls: list[tuple] = []
        self.fail = False

    async def retrieve_context(self, query: str, conversation_id: str):
        self.retrieval_queries.append((query, conversation_id))
        if self.fail:
            raise RuntimeError("database unavailable")
        return self.relevant

    async def most_recent_session_context(self, conversation_id: str):
        self.previous_queries.append(conversation_id)
        return self.previous

    async def recent_session_context(self, conversation_id: str):
        self.recent_calls += 1
        return "should not be auto-injected"

    async def index_conversation(self, conversation_id, llm_service, model):
        self.index_calls.append((conversation_id, llm_service, model))


class FakeLLM:
    def __init__(self, turns=None, fallback=None, unsupported=False):
        self.turns = list(turns or [])
        self.fallback = fallback or "ordinary answer"
        self.unsupported = unsupported
        self.tool_requests = []
        self.normal_requests = []

    async def generate_stream_with_tools(self, messages, tools, model=None, think=True):
        self.tool_requests.append((messages, tools, model, think))
        if self.unsupported:
            raise ToolCallingUnsupported("model does not support tools")
        turn = self.turns.pop(0) if self.turns else {"tokens": [self.fallback], "calls": []}
        for token in turn.get("tokens", []):
            yield {"token": token, "done": False}
        yield {
            "token": "",
            "done": True,
            "assistant_content": "".join(turn.get("tokens", [])),
            "tool_calls": turn.get("calls", []),
            "metrics": {"llm_total_ms": 1},
        }

    async def generate_stream(self, messages, model=None, temperature=None, think=True):
        self.normal_requests.append(messages)
        yield {"token": self.fallback, "done": False}
        yield {"token": "", "done": True, "metrics": {"llm_total_ms": 2}}


def tool_call(query="prior detail", arguments=None, name="search_memory", call_id="call-1"):
    return {
        "id": call_id,
        "name": name,
        "arguments": arguments if arguments is not None else {"query": query},
    }


async def collect(generator):
    return [chunk async for chunk in generator]


@pytest.mark.asyncio
@pytest.mark.parametrize("query", [
    "Explain BM25.",
    "Write a Python function to reverse a string.",
    "Translate this sentence into Hindi.",
    "Use the value I gave two messages ago in this conversation.",
])
async def test_no_tool_request_never_searches_memory(query):
    llm, memory = FakeLLM(fallback="answered from current context"), FakeMemory("saved fact")
    messages = [{"role": "system", "content": "Maya"}, {"role": "user", "content": query}]

    chunks = await collect(generate_with_memory_tools(llm, messages, memory, "conv-1"))

    assert not memory.retrieval_queries
    assert not memory.previous_queries
    assert any("Do not call tools for general knowledge" in call[0][0]["content"] for call in llm.tool_requests)
    assert chunks[-1]["done"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("query", [
    "Which embedding model did I use in Maya?",
    "What did we decide about my memory architecture?",
    "What was the name of my previous AI project?",
    "What did we discuss in our last conversation?",
])
async def test_requested_search_runs_only_after_tool_call(query):
    previous = "last conversation" in query
    call = tool_call(name="get_previous_session", arguments={}) if previous else tool_call(query=query)
    llm = FakeLLM(turns=[{"calls": [call]}, {"tokens": ["I found it."], "calls": []}])
    memory = FakeMemory("saved model: multi-qa-MiniLM", "last conversation transcript")

    chunks = await collect(generate_with_memory_tools(llm, [{"role": "user", "content": query}], memory, "conv-2"))

    assert len(llm.tool_requests) == 2
    if previous:
        assert memory.previous_queries == ["conv-2"]
        assert not memory.retrieval_queries
    else:
        assert memory.retrieval_queries == [(query, "conv-2")]
        assert not memory.previous_queries
    tool_result = llm.tool_requests[1][0][-1]
    assert tool_result["role"] == "tool"
    assert tool_result["tool_call_id"] == call["id"]
    assert "saved model" in tool_result["content"] or "last conversation" in tool_result["content"]
    assert chunks[-1]["done"] is True


@pytest.mark.asyncio
async def test_personal_facts_only_expose_search_tool_and_no_scope_argument():
    for query in ("Which embedding model did I use in Maya?", "What is my laptop serial number?"):
        llm = FakeLLM(turns=[{"calls": [tool_call(query=query)]}, {"tokens": ["I could not find it."], "calls": []}])
        memory = FakeMemory("The embedding model was sentence-transformers/multi-qa-MiniLM-L6-cos-v1.")
        await collect(generate_with_memory_tools(llm, [{"role": "user", "content": query}], memory, "c"))
        tools = llm.tool_requests[0][1]
        assert [item["function"]["name"] for item in tools] == ["search_memory"]
        assert "scope" not in tools[0]["function"]["parameters"]["properties"]
        assert memory.retrieval_queries == [(query, "c")]
        assert not memory.previous_queries


@pytest.mark.asyncio
async def test_previous_session_tool_is_temporally_gated_and_no_arg():
    query = "What did we discuss in our previous conversation?"
    llm = FakeLLM(turns=[{"calls": [tool_call(name="get_previous_session", arguments={})]}, {"tokens": ["We discussed it."], "calls": []}])
    memory = FakeMemory(previous="The prior conversation covered Maya memory retrieval.")
    await collect(generate_with_memory_tools(llm, [{"role": "user", "content": query}], memory, "c"))
    assert [item["function"]["name"] for item in llm.tool_requests[0][1]] == ["search_memory", "get_previous_session"]
    assert not memory.retrieval_queries
    assert memory.previous_queries == ["c"]
    result = json.loads(llm.tool_requests[1][0][-1]["content"])
    assert "Maya memory retrieval" in result["source_context"]


@pytest.mark.asyncio
async def test_embedding_model_exact_fact_reaches_tool_result_and_final_answer():
    model = "sentence-transformers/multi-qa-MiniLM-L6-cos-v1"
    source = f"Maya uses {model} for persistent-memory embeddings."
    llm = FakeLLM(turns=[
        {"calls": [tool_call(query="embedding model used by Maya")]},
        {"tokens": [f"The embedding model is {model}."]},
    ])
    memory = FakeMemory(source)
    chunks = await collect(generate_with_memory_tools(
        llm, [{"role": "user", "content": "Which embedding model did I use in Maya?"}], memory, "c",
    ))
    tool_message = llm.tool_requests[1][0][-1]
    assert model in json.loads(tool_message["content"])["source_context"]
    assert model in "".join(c.get("token", "") for c in chunks)
    assistant_tool_call = llm.tool_requests[1][0][-2]
    assert assistant_tool_call["tool_calls"][0]["id"] == tool_message["tool_call_id"]


@pytest.mark.asyncio
async def test_empty_result_is_returned_without_inventing_memory():
    llm = FakeLLM(turns=[{"calls": [tool_call()]}, {"tokens": ["I couldn't find that in saved memory."], "calls": []}])
    memory = FakeMemory("")
    await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "my personal fact?"}], memory, "c"))
    assert json.loads(llm.tool_requests[1][0][-1]["content"])["found"] is False


@pytest.mark.asyncio
async def test_unrelated_nonempty_retrieval_is_treated_as_evidence_to_check_not_an_answer():
    llm = FakeLLM(turns=[{"calls": [tool_call(query="laptop serial number")]}, {"tokens": ["I couldn't find a laptop serial number in the saved material."], "calls": []}])
    memory = FakeMemory("Project Cedar's delivery date is 2026-08-03.")
    await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "What is my laptop serial?"}], memory, "c"))
    result = json.loads(llm.tool_requests[1][0][-1]["content"])
    assert result["found"] is True  # Retrieval returned something, but it is unrelated.
    assert "delivery date" in result["source_context"]
    assert "Never invent a remembered answer" in llm.tool_requests[1][0][0]["content"]


@pytest.mark.asyncio
async def test_unrelated_retrieval_and_multi_memory_result_are_passed_as_source():
    llm = FakeLLM(turns=[{"calls": [tool_call(query="ports", call_id="multi") ]}, {"tokens": ["Both facts are ..."], "calls": []}])
    memory = FakeMemory("Fact from ORCHID: MQTT. Fact from RIVER: Kafka.")
    await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "compare old ports"}], memory, "c"))
    result = json.loads(llm.tool_requests[1][0][-1]["content"])
    assert result["found"] is True
    assert "ORCHID" in result["source_context"] and "RIVER" in result["source_context"]


@pytest.mark.asyncio
async def test_malformed_arguments_and_tool_errors_are_safe_tool_results():
    llm = FakeLLM(turns=[{"calls": [tool_call(arguments='{"query":') ]}, {"tokens": ["No saved result was available."], "calls": []}])
    memory = FakeMemory()
    await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "remember?"}], memory, "c"))
    assert "Malformed memory search request" in llm.tool_requests[1][0][-1]["content"]
    assert not memory.retrieval_queries

    llm = FakeLLM(turns=[{"calls": [tool_call()]}, {"tokens": ["Search unavailable."], "calls": []}])
    memory = FakeMemory(); memory.fail = True
    await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "remember?"}], memory, "c"))
    assert "Memory search failed" in llm.tool_requests[1][0][-1]["content"]


@pytest.mark.asyncio
async def test_repeated_calls_are_limited():
    turns = [{"calls": [tool_call(call_id=f"c{i}")]} for i in range(4)]
    llm, memory = FakeLLM(turns=turns), FakeMemory("fact")
    chunks = await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "search repeatedly"}], memory, "c"))
    assert len(memory.retrieval_queries) == 3
    assert llm.normal_requests
    assert chunks[-1]["done"] is True


@pytest.mark.asyncio
async def test_unsupported_provider_falls_back_without_memory_search():
    llm, memory = FakeLLM(fallback="I cannot retrieve prior sessions here.", unsupported=True), FakeMemory("secret")
    chunks = await collect(generate_with_memory_tools(llm, [{"role": "user", "content": "what did I use?"}], memory, "c"))
    assert chunks[-1]["done"] is True
    assert not memory.retrieval_queries
    assert "Persistent-memory tool unavailable" in llm.normal_requests[0][0]["content"]


class FakeConversationManager:
    def __init__(self):
        self.saved = []
        self.context_requests = []

    async def create_conversation(self, title):
        return {"id": "new-conversation", "title": title}

    async def get_conversation(self, conversation_id):
        return {"id": conversation_id}

    async def add_message(self, conversation_id, role, content, metrics=None):
        self.saved.append((conversation_id, role, content, metrics))

    async def get_context_messages(self, conversation_id, memory_context=None):
        self.context_requests.append((conversation_id, memory_context))
        return [{"role": "system", "content": "Maya"}, {"role": "user", "content": "hello"}]


@pytest.mark.asyncio
async def test_chat_sse_compatible_and_new_conversation_does_not_inject_recent_memory():
    llm, memory, manager = FakeLLM(fallback="hello back"), FakeMemory("secret"), FakeConversationManager()
    state = SimpleNamespace(llm_service=llm, conversation_manager=manager, memory_service=memory)
    request = Request({"type": "http", "app": SimpleNamespace(state=state)})
    response = await chat(request, ChatRequest(message="hello"))
    parts = [
        part.decode() if isinstance(part, bytes) else part
        async for part in response.body_iterator
    ]
    body = "".join(parts)
    await __import__("asyncio").sleep(0)

    assert response.media_type == "text/event-stream"
    assert "event: token" in body and "event: complete" in body
    assert "hello back" in body
    assert manager.context_requests == [("new-conversation", None)]
    assert memory.recent_calls == 0
    assert not memory.retrieval_queries
    assert any(role == "assistant" for _, role, _, _ in manager.saved)
    assert len(memory.index_calls) == 1


@pytest.mark.asyncio
async def test_ollama_stream_assembles_tool_calls_and_converts_tool_messages(monkeypatch):
    service = OllamaLLMService()
    chunks = [
        SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[])),
        SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[SimpleNamespace(function=SimpleNamespace(name="search_memory", arguments={"query": "x"}))])),
    ]

    class Client:
        async def chat(self, **kwargs):
            self.kwargs = kwargs
            async def stream():
                for chunk in chunks:
                    yield chunk
            return stream()

    client = Client(); service._client = client
    output = await collect(service.generate_stream_with_tools([{"role": "user", "content": "x"}], [{"type": "function"}], model="qwen3.5:4b"))
    assert output[-1]["tool_calls"][0]["name"] == "search_memory"
    assert output[-1]["tool_calls"][0]["arguments"]["query"] == "x"
    prepared = service._tool_messages([
        {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {"name": "search_memory", "arguments": {"query": "x"}}}]},
        {"role": "tool", "tool_call_id": "1", "name": "search_memory", "content": "{}"},
    ])
    assert "id" not in prepared[0]["tool_calls"][0]
    assert prepared[1]["tool_name"] == "search_memory"


@pytest.mark.asyncio
async def test_ollama_tool_parameter_rejection_is_reported_as_unsupported():
    service = OllamaLLMService()
    class Client:
        async def chat(self, **kwargs):
            raise TypeError("unexpected keyword argument 'tools'")
    service._client = Client()
    with pytest.raises(ToolCallingUnsupported):
        await collect(service.generate_stream_with_tools([{"role": "user", "content": "x"}], [{"type": "function"}]))


@pytest.mark.asyncio
async def test_litellm_stream_assembles_fragmented_arguments_and_routes_groq(monkeypatch):
    from app.services.llm import litellm as module

    fragments = [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=[SimpleNamespace(index=0, id="groq-call", function=SimpleNamespace(name="search_memory", arguments='{"query":"model"'))]))]),
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=[SimpleNamespace(index=0, id=None, function=SimpleNamespace(name=None, arguments='}'))]))]),
    ]

    class Response:
        def __aiter__(self):
            async def stream():
                for item in fragments:
                    yield item
            return stream()

    captured = {}
    async def fake_acompletion(**kwargs):
        captured.update(kwargs)
        return Response()
    monkeypatch.setattr(module, "acompletion", fake_acompletion)
    service = LiteLLMService(api_key="test-key", model="llama-3.3-70b-versatile", provider="groq")
    output = await collect(service.generate_stream_with_tools([{"role": "user", "content": "model?"}], [{"type": "function"}]))
    assert captured["custom_llm_provider"] == "groq"
    assert captured["stream"] is True and captured["tools"]
    call = output[-1]["tool_calls"][0]
    assert json.loads(call["arguments"]) == {"query": "model"}


@pytest.mark.asyncio
async def test_litellm_unsupported_tool_api_is_reported_for_explicit_fallback(monkeypatch):
    from app.services.llm import litellm as module

    async def unsupported(**kwargs):
        raise RuntimeError("This model does not support tool_choice or function calling")
    monkeypatch.setattr(module, "acompletion", unsupported)
    service = LiteLLMService(api_key="test-key", model="limited-model", provider="other")
    with pytest.raises(ToolCallingUnsupported):
        await collect(service.generate_stream_with_tools([{"role": "user", "content": "remember?"}], [{"type": "function"}]))
