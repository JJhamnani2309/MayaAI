"""Maya AI Assistant - Core Configuration."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Server ──────────────────────────────────────────────────────────
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "info"

    # ── Ollama / LLM ───────────────────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:4b"
    ollama_context_length: int = 4096
    ollama_temperature: float = 0.7

    # ── STT (faster-whisper) ───────────────────────────────────────────
    stt_model_size: str = "base"
    stt_device: str = "cpu"
    stt_compute_type: str = "int8"

    # ── TTS (Piper) ───────────────────────────────────────────────────
    tts_voice: str = "en_US-lessac-medium"
    tts_speaker_id: int = 0
    tts_speech_rate: float = 1.0

    # ── Conversation ──────────────────────────────────────────────────
    conversation_history_limit: int = 20
    conversation_db_path: str = "data/maya.db"

    # ── Persistent memory ─────────────────────────────────────────────
    # This is deliberately separate from the chat model. It produces vectors
    # used only to find relevant past conversations with SentenceTransformers.
    # Keeping it fixed makes vectors comparable when the chat provider changes.
    memory_embedding_model: str = "sentence-transformers/multi-qa-MiniLM-L6-cos-v1"
    memory_embedding_device: str = "cpu"
    memory_recent_sessions: int = 3
    memory_retrieval_limit: int = 5

    # ── System Prompt ─────────────────────────────────────────────────
    system_prompt: str = (
        "You are Maya, a helpful, concise, and friendly AI assistant. "
        "You respond naturally and conversationally. Keep responses clear "
        "and to the point unless the user asks for detail."
    )

    # ── Audio Constraints ─────────────────────────────────────────────
    max_audio_upload_mb: int = 25
    allowed_audio_types: list[str] = [
        "audio/webm",
        "audio/wav",
        "audio/wave",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/ogg",
        "audio/flac",
        "application/octet-stream",  # fallback for browsers
    ]

    @property
    def db_path(self) -> Path:
        return Path(self.conversation_db_path)

    @property
    def max_audio_upload_bytes(self) -> int:
        return self.max_audio_upload_mb * 1024 * 1024


settings = Settings()
