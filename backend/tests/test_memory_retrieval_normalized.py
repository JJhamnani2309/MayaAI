"""Regression coverage for benchmark C normalized memory ranking."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from app.services.memory.service import MemoryService


def memory(mid: str, content: str, topics: str = "", embedding=None, title: str = "Fixture"):
    return {
        "id": mid,
        "conversation_id": f"conversation-{mid}",
        "kind": "fact",
        "title": title,
        "topics": topics,
        "content": content,
        "embedding": embedding,
        "created_at": "2026-01-01T00:00:00+00:00",
    }


def rank_ids(query: str, rows: list[dict], query_vector=None) -> list[str]:
    return [row["id"] for row, _ in MemoryService()._rank_memory_items(query, query_vector, rows)]


def test_exact_incident_and_cluster_identifiers_beat_one_digit_distractor():
    rows = [
        memory("inc-4822", "INC-4822 cluster edge-drain listener is 8443", "INC-4822 cluster"),
        memory("inc-4821", "INC-4821 cluster edge-drain listener is 8443", "INC-4821 cluster"),
    ]
    assert rank_ids("Which cluster has INC-4821?", rows) == ["inc-4821", "inc-4822"]


def test_similar_project_and_model_names_remain_distinct():
    rows = [
        memory("model-a", "Project Ember uses model Orion-4-2.", "Ember Orion-4-2"),
        memory("model-b", "Project Ember uses model Orion-4-3.", "Ember Orion-4-3"),
    ]
    assert rank_ids("What model does Ember use, Orion-4-3?", rows) == ["model-b", "model-a"]


def test_technical_terms_and_underscore_normalization_match_benchmark_c():
    rows = [memory("tls", "ORCHID uses mTLS over grpc-web.", "mTLS grpc_web ORCHID")]
    assert rank_ids("Which transport uses ORCHID mTLS grpc_web?", rows) == ["tls"]
    assert "grpc-web" in MemoryService._normalized_terms("grpc_web")


def test_negations_and_qualifiers_are_not_stopwords():
    terms = MemoryService._normalized_terms("not disable without exact previous listener")
    assert {"not", "disable", "without", "exact", "previou", "listener"} <= terms


def test_paraphrase_keeps_semantic_score_and_normalized_lexical_components():
    rows = [memory("paraphrase", "Tallinn passengers board at Gate B12.", "Tallinn boarding gate", [1.0, 0.0])]
    ranked = MemoryService()._rank_memory_items("Where do I board in Tallinn?", [1.0, 0.0], rows)
    assert [row["id"] for row, _ in ranked] == ["paraphrase"]
    score = ranked[0][1]
    assert score["semantic"] == pytest.approx(1.0)
    assert score["lexical"] > 0.0
    assert score["topic"] > 0.0
    assert score["score"] == pytest.approx(0.68 * score["semantic"] + 0.24 * score["lexical"] + 0.08 * score["topic"])


def test_multi_memory_query_keeps_all_distinct_support_records():
    rows = [
        memory("orchid-transport", "ORCHID transport is MQTT.", "ORCHID transport MQTT", [1.0, 0.0]),
        memory("orchid-port", "ORCHID TCP listener is 1883.", "ORCHID TCP listener port", [1.0, 0.0]),
        memory("river-decoy", "RIVER transport is Kafka on port 9092.", "RIVER transport Kafka port", [0.0, 1.0]),
    ]
    selected = rank_ids("For ORCHID give transport and exact TCP listener", rows, [1.0, 0.0])
    assert {"orchid-transport", "orchid-port"} <= set(selected)
    assert "river-decoy" not in selected


@pytest.mark.asyncio
async def test_duplicate_memory_content_is_only_rendered_once(monkeypatch):
    from app.services.memory import service as service_module

    rows = [
        memory("duplicate-a", "ORCHID archive key is orchid-77.", "ORCHID archive"),
        memory("duplicate-b", "ORCHID archive key is orchid-77.", "ORCHID archive"),
    ]
    for row in rows:
        row.update(source_message_ids="[]")

    class RowsCursor:
        async def fetchall(self):
            return rows

    class RowsDatabase:
        async def execute(self, *_args):
            return RowsCursor()

        async def close(self):
            return None

    async def fake_db():
        return RowsDatabase()

    async def no_embedding(_query):
        return None

    monkeypatch.setattr(service_module, "get_db", fake_db)
    service = MemoryService()
    service._embed = no_embedding
    context = await service.retrieve_context("What is the ORCHID archive key?")
    assert context.count("ORCHID archive key is orchid-77.") == 1


def test_missing_and_malformed_vectors_keep_lexical_retrieval():
    rows = [
        memory("no-vector", "Ember owner is Dana.", "Ember owner", None),
        memory("bad-vector", "Ember owner is a different team.", "Ember owner", "not-json"),
    ]
    ranked = MemoryService()._rank_memory_items("Who owns Ember?", None, rows)
    assert {row["id"] for row, _ in ranked} == {"no-vector", "bad-vector"}
    assert all(score["semantic"] == 0.0 for _, score in ranked)


@pytest.mark.asyncio
async def test_semantic_model_loading_failure_falls_back_to_lexical_matching(monkeypatch):
    from app.services.memory import service as service_module

    attempts = []

    def fail_load(*args, **kwargs):
        attempts.append(1)
        raise OSError("model unavailable")

    async def immediate(function, *args, **kwargs):
        return function(*args, **kwargs)

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=fail_load))
    monkeypatch.setattr(service_module.asyncio, "to_thread", immediate)
    service = MemoryService()
    assert await service._embed("synthetic query") is None
    assert await service._embed("another synthetic query") is None
    assert len(attempts) == 1
    rows = [memory("lexical", "The exact ORCHID listener is TCP 1883.", "ORCHID TCP listener")]
    ranked = service._rank_memory_items("ORCHID exact TCP listener", None, rows)
    assert [row["id"] for row, _ in ranked] == ["lexical"]


def test_empty_queries_and_empty_candidate_sets_return_no_rankings():
    service = MemoryService()
    assert service._rank_memory_items("", [1.0], []) == []
    assert service._rank_memory_items("incident INC-4821", None, []) == []


class EmptyCursor:
    async def fetchall(self):
        return []


class EmptyDatabase:
    async def execute(self, *_args):
        return EmptyCursor()

    async def close(self):
        return None


@pytest.mark.asyncio
async def test_missing_derived_memories_preserve_lookup_then_transcript_fallback(monkeypatch):
    from app.services.memory import service as service_module

    async def no_embedding(_query):
        return None

    monkeypatch.setattr(service_module, "get_db", lambda: _return_empty_db())
    instance = MemoryService()
    instance._embed = no_embedding
    fallback_calls = []

    async def lookup(_query, _embedding, _conversation_id):
        fallback_calls.append("lookup")
        return "lookup summary fallback"

    async def transcript(_query, _conversation_id):
        fallback_calls.append("transcript")
        return "raw transcript fallback"

    instance._lookup_context = lookup
    instance._raw_transcript_context = transcript
    assert await instance.retrieve_context("a query", "current") == "lookup summary fallback"
    assert fallback_calls == ["lookup"]

    async def no_lookup(_query, _embedding, _conversation_id):
        fallback_calls.append("lookup-empty")
        return ""

    instance._lookup_context = no_lookup
    assert await instance.retrieve_context("another query", "current") == "raw transcript fallback"
    assert fallback_calls[-2:] == ["lookup-empty", "transcript"]


async def _return_empty_db():
    return EmptyDatabase()
