"""Maya AI Assistant - faster-whisper STT service implementation."""

import time
import logging
import asyncio
from pathlib import Path
from typing import Any

from faster_whisper import WhisperModel

from app.core.config import settings
from app.services.stt.base import BaseSTTService

logger = logging.getLogger(__name__)


class WhisperSTTService(BaseSTTService):
    """STT service using faster-whisper with CPU inference."""

    def __init__(self) -> None:
        self._model: WhisperModel | None = None
        self._model_size = settings.stt_model_size
        self._device = settings.stt_device
        self._compute_type = settings.stt_compute_type
        logger.info(
            "WhisperSTTService initialized (lazy load) — model=%s, device=%s, compute=%s",
            self._model_size, self._device, self._compute_type,
        )

    def _ensure_model_loaded(self) -> WhisperModel:
        """Lazy load the Whisper model on first transcription request."""
        if self._model is None:
            logger.info(
                "Loading faster-whisper model '%s' (device=%s, compute=%s)...",
                self._model_size, self._device, self._compute_type,
            )
            t_start = time.perf_counter()
            self._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type,
                download_root=None,  # Use default cache
            )
            load_time = (time.perf_counter() - t_start) * 1000
            logger.info("Whisper model loaded in %.1f ms", load_time)
        return self._model

    async def transcribe(self, audio_path: Path) -> dict:
        """
        Transcribe audio file to text using faster-whisper.

        faster-whisper is synchronous, so we run it in a thread pool to avoid blocking.
        """
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        logger.info("Transcribing audio: %s", audio_path)
        t_start = time.perf_counter()

        # Run in thread pool to avoid blocking async event loop
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, self._transcribe_sync, audio_path)

        processing_time_ms = (time.perf_counter() - t_start) * 1000
        result["processing_time_ms"] = round(processing_time_ms, 1)

        logger.info(
            "Transcription complete: '%s' (%.1f ms, lang=%s)",
            result["text"][:50] + ("..." if len(result["text"]) > 50 else ""),
            processing_time_ms,
            result.get("language"),
        )

        return result

    def _transcribe_sync(self, audio_path: Path) -> dict:
        """Synchronous transcription logic (runs in thread pool)."""
        model = self._ensure_model_loaded()

        # Transcribe with faster-whisper
        segments, info = model.transcribe(
            str(audio_path),
            language=None,  # Auto-detect
            beam_size=5,
            vad_filter=True,  # Voice activity detection
            vad_parameters=dict(
                min_silence_duration_ms=500,
            ),
        )

        # Concatenate all segments
        text_parts = []
        for segment in segments:
            text_parts.append(segment.text.strip())

        full_text = " ".join(text_parts).strip()

        return {
            "text": full_text,
            "language": info.language if hasattr(info, "language") else None,
            "confidence": (
                round(info.language_probability, 3)
                if hasattr(info, "language_probability")
                else None
            ),
            "duration_sec": (
                round(info.duration, 2) if hasattr(info, "duration") else None
            ),
        }

    async def check_health(self) -> dict:
        """Check if faster-whisper is available and model can be loaded."""
        try:
            # Try to ensure model is loaded
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._ensure_model_loaded)

            return {
                "available": True,
                "detail": f"faster-whisper ready (model={self._model_size}, device={self._device})",
                "model_size": self._model_size,
                "device": self._device,
                "compute_type": self._compute_type,
            }
        except Exception as e:
            logger.error("STT health check failed: %s", e)
            return {
                "available": False,
                "detail": f"faster-whisper initialization failed: {e}",
            }
