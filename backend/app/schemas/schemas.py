"""Maya AI Assistant - Pydantic schemas for API request/response validation."""

from datetime import datetime
from pydantic import BaseModel, Field


# ── Chat ──────────────────────────────────────────────────────────────────────


class ChatMessage(BaseModel):
    """A single message in a conversation."""
    role: str = Field(..., pattern="^(system|user|assistant)$")
    content: str = Field(..., min_length=1)


class ChatRequest(BaseModel):
    """Request to send a chat message."""
    conversation_id: str | None = Field(
        default=None,
        description="Conversation ID. If None, a new conversation is created.",
    )
    message: str = Field(..., min_length=1, max_length=10000)
    model: str | None = Field(
        default=None,
        description="Model to use (e.g., 'qwen3.5:4b', 'gpt-4'). Uses default if not specified.",
    )
    think: bool = Field(
        default=True,
        description="Enable thinking mode for models that support it (e.g., Qwen).",
    )
    provider: str | None = Field(
        default=None,
        description="LLM provider: 'ollama', 'openai', 'anthropic', or 'google'. Defaults to 'ollama'.",
    )
    api_key: str | None = Field(
        default=None,
        description="API key for cloud provider. Uses server default if not provided.",
    )


class ChatTokenEvent(BaseModel):
    """A single streamed token from the LLM."""
    token: str
    done: bool = False


class ChatResponseMetrics(BaseModel):
    """Performance metrics for a chat response."""
    llm_first_token_ms: float | None = None
    llm_tokens_per_sec: float | None = None
    llm_total_ms: float | None = None
    token_count: int | None = None


class ChatCompleteEvent(BaseModel):
    """Sent when LLM streaming is complete."""
    conversation_id: str
    full_response: str
    metrics: ChatResponseMetrics


# ── Conversation ──────────────────────────────────────────────────────────────


class ConversationCreate(BaseModel):
    """Request to create a new conversation."""
    title: str = Field(default="New Conversation", max_length=200)


class ConversationSummary(BaseModel):
    """Brief conversation info for listing."""
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0


class MessageOut(BaseModel):
    """A message as returned by the API."""
    id: int
    role: str
    content: str
    created_at: str
    stt_latency_ms: float | None = None
    llm_first_token_ms: float | None = None
    llm_tokens_per_sec: float | None = None
    llm_total_ms: float | None = None
    tts_latency_ms: float | None = None
    total_latency_ms: float | None = None


class ConversationDetail(BaseModel):
    """Full conversation with messages."""
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[MessageOut] = []


# ── Persistent memory ────────────────────────────────────────────────────────


class MemoryItemOut(BaseModel):
    """A removable, source-backed persistent memory."""
    id: str
    conversation_id: str
    conversation_title: str
    kind: str
    content: str
    topics: str
    source_message_ids: str
    created_at: str


# ── Voice ─────────────────────────────────────────────────────────────────────


class TranscriptionResult(BaseModel):
    """Result of speech-to-text transcription."""
    text: str
    language: str | None = None
    confidence: float | None = None
    duration_sec: float | None = None
    processing_time_ms: float


class SpeakRequest(BaseModel):
    """Request to generate speech audio."""
    text: str = Field(..., min_length=1, max_length=5000)
    voice: str | None = None


# ── Health ────────────────────────────────────────────────────────────────────


class ServiceStatus(BaseModel):
    """Status of a single service."""
    available: bool
    detail: str = ""
    latency_ms: float | None = None


class HealthResponse(BaseModel):
    """Application health check response."""
    status: str = "ok"
    version: str = "0.1.0"
    ollama: ServiceStatus
    stt: ServiceStatus
    tts: ServiceStatus
