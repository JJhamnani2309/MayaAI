"""Maya AI Assistant - Abstract base class for STT services."""

from abc import ABC, abstractmethod
from pathlib import Path


class BaseSTTService(ABC):
    """Interface for Speech-to-Text backends."""

    @abstractmethod
    async def transcribe(self, audio_path: Path) -> dict:
        """
        Transcribe an audio file to text.

        Args:
            audio_path: Path to the audio file.

        Returns:
            {
                "text": str,
                "language": str | None,
                "confidence": float | None,
                "duration_sec": float | None,
                "processing_time_ms": float,
            }
        """
        ...

    @abstractmethod
    async def check_health(self) -> dict:
        """Check if the STT service is available."""
        ...
