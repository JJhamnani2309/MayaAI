"""Maya AI Assistant - Abstract base class for TTS services."""

from abc import ABC, abstractmethod
from pathlib import Path


class BaseTTSService(ABC):
    """Interface for Text-to-Speech backends."""

    @abstractmethod
    async def synthesize(self, text: str, voice: str | None = None) -> Path:
        """
        Convert text to speech audio.

        Args:
            text: The text to speak.
            voice: Optional voice override.

        Returns:
            Path to the generated audio WAV file.
        """
        ...

    @abstractmethod
    async def check_health(self) -> dict:
        """Check if the TTS service is available."""
        ...
