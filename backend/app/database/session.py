"""Maya AI Assistant - SQLite database session management."""

import aiosqlite
import logging
from pathlib import Path
from app.core.config import settings

logger = logging.getLogger(__name__)

# SQL schema for conversation persistence
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'New Conversation',
    title_refined_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('system', 'user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    -- Performance metrics captured per message
    stt_latency_ms REAL,
    llm_first_token_ms REAL,
    llm_tokens_per_sec REAL,
    llm_total_ms REAL,
    tts_latency_ms REAL,
    total_latency_ms REAL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_id
    ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_created_at
    ON messages(created_at);

-- A compact, inspectable record for every completed session. `topics` is
-- intentionally comma-separated so it remains easy to inspect and search.
CREATE TABLE IF NOT EXISTS conversation_lookup (
    conversation_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    topics TEXT NOT NULL DEFAULT '',
    keywords TEXT NOT NULL DEFAULT '',
    embedding TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

-- Facts and source-backed question/answer exchanges are separately removable
-- memories. Embeddings are JSON arrays to keep the first implementation fully
-- portable with SQLite.
CREATE TABLE IF NOT EXISTS memory_items (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('fact', 'exchange', 'summary')),
    content TEXT NOT NULL,
    topics TEXT NOT NULL DEFAULT '',
    source_message_ids TEXT NOT NULL DEFAULT '[]',
    embedding TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_memory_items_conversation
    ON memory_items(conversation_id);
CREATE INDEX IF NOT EXISTS idx_memory_items_kind
    ON memory_items(kind);
"""


async def get_db() -> aiosqlite.Connection:
    """Create and return a database connection."""
    db_path = settings.db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)

    db = await aiosqlite.connect(str(db_path))
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db() -> None:
    """Initialize the database schema."""
    logger.info("Initializing database at %s", settings.db_path)
    db = await get_db()
    try:
        await db.executescript(SCHEMA_SQL)
        # Existing installations predate title refinement. SQLite does not add
        # columns through CREATE TABLE IF NOT EXISTS, so migrate it explicitly.
        cursor = await db.execute("PRAGMA table_info(conversations)")
        columns = {row["name"] for row in await cursor.fetchall()}
        if "title_refined_at" not in columns:
            await db.execute("ALTER TABLE conversations ADD COLUMN title_refined_at TEXT")
        await db.commit()
        logger.info("Database schema initialized successfully")
    finally:
        await db.close()
