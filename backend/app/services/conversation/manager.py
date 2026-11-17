"""Maya AI Assistant - Conversation manager with SQLite persistence."""

import uuid
import logging
import re
from datetime import datetime, timezone

from app.core.config import settings
from app.database.session import get_db

logger = logging.getLogger(__name__)


def title_from_first_message(message: str, limit: int = 60) -> str:
    """Build the stable sidebar title from a session's first user message."""
    cleaned = re.sub(r"\s+", " ", message).strip()
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1].rstrip() + "…"


class ConversationManager:
    """Manages conversation lifecycle, message storage, and context retrieval."""

    def __init__(self) -> None:
        self._history_limit = settings.conversation_history_limit
        self._system_prompt = settings.system_prompt

    async def create_conversation(self, title: str = "New Conversation") -> dict:
        """Create a new conversation and return its metadata."""
        conversation_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        db = await get_db()
        try:
            await db.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conversation_id, title, now, now),
            )
            await db.commit()
            logger.info("Created conversation %s: '%s'", conversation_id, title)
            return {
                "id": conversation_id,
                "title": title,
                "created_at": now,
                "updated_at": now,
            }
        finally:
            await db.close()

    async def list_conversations(self) -> list[dict]:
        """List all conversations with message counts."""
        db = await get_db()
        try:
            cursor = await db.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       COUNT(m.id) as message_count
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                """
            )
            rows = await cursor.fetchall()
            return [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "message_count": row["message_count"],
                }
                for row in rows
            ]
        finally:
            await db.close()

    async def get_conversation(self, conversation_id: str) -> dict | None:
        """Get full conversation with all messages."""
        db = await get_db()
        try:
            cursor = await db.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
                (conversation_id,),
            )
            conv = await cursor.fetchone()
            if not conv:
                return None

            cursor = await db.execute(
                """SELECT id, role, content, created_at,
                          stt_latency_ms, llm_first_token_ms, llm_tokens_per_sec,
                          llm_total_ms, tts_latency_ms, total_latency_ms
                   FROM messages
                   WHERE conversation_id = ?
                   ORDER BY created_at ASC""",
                (conversation_id,),
            )
            messages = await cursor.fetchall()

            return {
                "id": conv["id"],
                "title": conv["title"],
                "created_at": conv["created_at"],
                "updated_at": conv["updated_at"],
                "messages": [
                    {
                        "id": m["id"],
                        "role": m["role"],
                        "content": m["content"],
                        "created_at": m["created_at"],
                        "stt_latency_ms": m["stt_latency_ms"],
                        "llm_first_token_ms": m["llm_first_token_ms"],
                        "llm_tokens_per_sec": m["llm_tokens_per_sec"],
                        "llm_total_ms": m["llm_total_ms"],
                        "tts_latency_ms": m["tts_latency_ms"],
                        "total_latency_ms": m["total_latency_ms"],
                    }
                    for m in messages
                ],
            }
        finally:
            await db.close()

    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation and its messages. Returns True if found."""
        db = await get_db()
        try:
            cursor = await db.execute(
                "DELETE FROM conversations WHERE id = ?",
                (conversation_id,),
            )
            await db.commit()
            deleted = cursor.rowcount > 0
            if deleted:
                logger.info("Deleted conversation %s", conversation_id)
            return deleted
        finally:
            await db.close()

    async def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metrics: dict | None = None,
    ) -> int:
        """Add a message to a conversation and return its ID."""
        now = datetime.now(timezone.utc).isoformat()
        metrics = metrics or {}

        db = await get_db()
        try:
            cursor = await db.execute(
                """INSERT INTO messages
                   (conversation_id, role, content, created_at,
                    stt_latency_ms, llm_first_token_ms, llm_tokens_per_sec,
                    llm_total_ms, tts_latency_ms, total_latency_ms)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    conversation_id,
                    role,
                    content,
                    now,
                    metrics.get("stt_latency_ms"),
                    metrics.get("llm_first_token_ms"),
                    metrics.get("llm_tokens_per_sec"),
                    metrics.get("llm_total_ms"),
                    metrics.get("tts_latency_ms"),
                    metrics.get("total_latency_ms"),
                ),
            )
            # Update conversation timestamp
            await db.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
            await db.commit()
            message_id = cursor.lastrowid
            logger.debug(
                "Added %s message to conversation %s (id=%d)",
                role, conversation_id, message_id,
            )
            return message_id
        finally:
            await db.close()

    async def get_context_messages(
        self,
        conversation_id: str,
        memory_context: str | None = None,
    ) -> list[dict[str, str]]:
        """
        Get the sliding window of messages to send to the LLM.

        Returns the system prompt + last N messages (configurable).
        This prevents unbounded context growth.
        """
        db = await get_db()
        try:
            cursor = await db.execute(
                """SELECT role, content FROM messages
                   WHERE conversation_id = ?
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (conversation_id, self._history_limit),
            )
            rows = await cursor.fetchall()
            # Reverse to chronological order
            history = [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

            # Prepend system prompt and only the selected, source-backed memory.
            system_prompt = self._system_prompt
            if memory_context:
                system_prompt += (
                    "\n\nUse the following saved context only when it helps answer the "
                    "user. It may describe earlier conversations, so do not present it as "
                    "current fact unless it is relevant.\n\n" + memory_context
                )
            messages = [{"role": "system", "content": system_prompt}]
            messages.extend(history)

            logger.debug(
                "Context for %s: system + %d messages (limit=%d)",
                conversation_id, len(history), self._history_limit,
            )
            return messages
        finally:
            await db.close()

    async def update_title(self, conversation_id: str, title: str) -> None:
        """Update a conversation's title."""
        db = await get_db()
        try:
            await db.execute(
                "UPDATE conversations SET title = ? WHERE id = ?",
                (title, conversation_id),
            )
            await db.commit()
        finally:
            await db.close()

    async def migrate_legacy_titles(self) -> int:
        """Give pre-existing generic sessions a title from their first user message."""
        db = await get_db()
        try:
            cursor = await db.execute(
                """SELECT c.id,
                          (SELECT m.content FROM messages m
                           WHERE m.conversation_id = c.id AND m.role = 'user'
                           ORDER BY m.created_at ASC, m.id ASC LIMIT 1) AS first_message
                   FROM conversations c
                   WHERE c.title = 'New Conversation'"""
            )
            rows = await cursor.fetchall()
            updated = 0
            for row in rows:
                if not row["first_message"]:
                    continue
                await db.execute(
                    "UPDATE conversations SET title = ? WHERE id = ?",
                    (title_from_first_message(row["first_message"]), row["id"]),
                )
                updated += 1
            if updated:
                await db.commit()
                logger.info("Migrated titles for %d legacy conversations", updated)
            return updated
        finally:
            await db.close()
