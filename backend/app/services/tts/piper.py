"""Maya AI Assistant - Piper TTS service implementation."""

import time
import logging
import asyncio
import hashlib
import subprocess
from pathlib import Path

from app.core.config import settings
from app.services.tts.base import BaseTTSService

logger = logging.getLogger(__name__)


class PiperTTSService(BaseTTSService):
    """TTS service using Piper for fast, offline speech synthesis."""

    def __init__(self) -> None:
        self._voice_name = settings.tts_voice
        self._speaker_id = settings.tts_speaker_id
        self._speech_rate = settings.tts_speech_rate
        self._audio_cache_dir = Path("data/tts_cache")
        self._model_dir = Path("data/piper_models")
        self._audio_cache_dir.mkdir(parents=True, exist_ok=True)
        self._model_dir.mkdir(parents=True, exist_ok=True)
        self._piper_available = False
        self._model_path: Path | None = None
        logger.info(
            "PiperTTSService initialized — voice=%s, speaker=%d, rate=%.2f",
            self._voice_name, self._speaker_id, self._speech_rate,
        )

    def _check_piper_installed(self) -> bool:
        """Check if piper CLI is available."""
        try:
            # Try with 'piper' in PATH or use 'which' to find it
            import shutil
            piper_path = shutil.which("piper")
            if piper_path:
                result = subprocess.run(
                    [piper_path, "--version"],
                    capture_output=True,
                    timeout=5,
                )
                return result.returncode == 0
            return False
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def _get_model_path(self, voice_name: str) -> Path:
        """Get the path to the voice model file."""
        # Piper models are typically named like: en_US-lessac-medium.onnx
        model_file = self._model_dir / f"{voice_name}.onnx"
        return model_file

    async def synthesize(self, text: str, voice: str | None = None) -> Path:
        """
        Synthesize speech from text using Piper.

        Returns path to generated WAV file (cached based on text hash).
        """
        if not text or not text.strip():
            raise ValueError("Empty text provided for TTS")

        # Create cache key from text + voice + speaker
        voice_key = voice or self._voice_name
        cache_key = hashlib.md5(
            f"{voice_key}:{self._speaker_id}:{text}".encode()
        ).hexdigest()
        cache_path = self._audio_cache_dir / f"{cache_key}.wav"

        # Return cached audio if exists
        if cache_path.exists():
            logger.debug("TTS cache hit: %s", cache_key)
            return cache_path

        logger.info("Synthesizing speech: %d chars", len(text))
        t_start = time.perf_counter()

        # Run synthesis in thread pool
        loop = asyncio.get_event_loop()
        result_path = await loop.run_in_executor(
            None, self._synthesize_sync, text, voice, cache_path
        )

        synthesis_time_ms = (time.perf_counter() - t_start) * 1000
        logger.info(
            "TTS synthesis complete: %.1f ms for %d chars (%.1f chars/sec)",
            synthesis_time_ms,
            len(text),
            len(text) / (synthesis_time_ms / 1000) if synthesis_time_ms > 0 else 0,
        )

        return result_path

    def _synthesize_sync(self, text: str, voice: str | None, output_path: Path) -> Path:
        """Synchronous synthesis logic using piper CLI (runs in thread pool)."""
        import shutil

        voice_key = voice or self._voice_name
        model_path = self._get_model_path(voice_key)

        if not model_path.exists():
            # Try to download the model
            logger.info("Model not found, attempting download: %s", voice_key)
            self._download_model(voice_key)

        if not model_path.exists():
            raise FileNotFoundError(
                f"Piper model not found: {model_path}. "
                f"Please download it from https://github.com/rhasspy/piper/releases"
            )

        # Find piper executable
        piper_exe = shutil.which("piper")
        if not piper_exe:
            raise RuntimeError("Piper CLI not found in PATH")

        # Use piper CLI to synthesize
        try:
            cmd = [
                piper_exe,
                "-m", str(model_path),
                "-f", str(output_path),
            ]

            if self._speaker_id is not None:
                cmd.extend(["-s", str(self._speaker_id)])

            result = subprocess.run(
                cmd,
                input=text.encode("utf-8"),
                capture_output=True,
                timeout=30,
                check=True,
            )

            if result.returncode != 0:
                raise RuntimeError(f"Piper synthesis failed: {result.stderr.decode()}")

            return output_path

        except subprocess.TimeoutExpired:
            raise RuntimeError("Piper synthesis timed out")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"Piper error: {e.stderr.decode()}")
        except FileNotFoundError:
            raise RuntimeError(
                "Piper CLI not found. Install with: pip install piper-tts or download from "
                "https://github.com/rhasspy/piper/releases"
            )

    def _download_model(self, voice_name: str) -> None:
        """Attempt to download voice model using piper download command."""
        try:
            logger.info("Downloading Piper voice model: %s", voice_name)
            subprocess.run(
                ["piper", "--download-dir", str(self._model_dir), "download", voice_name],
                capture_output=True,
                timeout=120,
                check=True,
            )
        except Exception as e:
            logger.error("Model download failed: %s", e)
            logger.info(
                "Manual download: Visit https://github.com/rhasspy/piper/releases/tag/v1.2.0 "
                "and download the %s.onnx and %s.onnx.json files to %s",
                voice_name, voice_name, self._model_dir,
            )

    async def check_health(self) -> dict:
        """Check if Piper TTS is available."""
        try:
            # Check if piper CLI is available
            loop = asyncio.get_event_loop()
            piper_available = await loop.run_in_executor(None, self._check_piper_installed)

            if not piper_available:
                return {
                    "available": False,
                    "detail": "Piper CLI not found. Install: pip install piper-tts",
                }

            # Check if model exists
            model_path = self._get_model_path(self._voice_name)
            if not model_path.exists():
                return {
                    "available": False,
                    "detail": f"Voice model not found: {model_path}. Will download on first use.",
                }

            return {
                "available": True,
                "detail": f"Piper TTS ready (voice={self._voice_name}, speaker={self._speaker_id})",
                "voice": self._voice_name,
                "speaker_id": self._speaker_id,
                "speech_rate": self._speech_rate,
            }
        except Exception as e:
            logger.error("TTS health check failed: %s", e)
            return {
                "available": False,
                "detail": f"Piper TTS check failed: {e}",
            }
