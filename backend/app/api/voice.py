"""Maya AI Assistant - Voice endpoints (transcribe + speak)."""

import time
import tempfile
import logging
from pathlib import Path

from fastapi import APIRouter, Request, HTTPException, UploadFile, File
from fastapi.responses import FileResponse

from app.core.config import settings
from app.schemas.schemas import TranscriptionResult, SpeakRequest

logger = logging.getLogger(__name__)

router = APIRouter(tags=["voice"])


@router.post("/api/voice/transcribe", response_model=TranscriptionResult)
async def transcribe_audio(
    request: Request,
    audio: UploadFile | None = File(None),
    file: UploadFile | None = File(None),
):
    """
    Transcribe uploaded audio to text using the STT engine.

    Accepts audio files up to the configured max size via either 'audio' or 'file' field.
    Returns transcription text with metadata and timing.
    """
    stt_service = request.app.state.stt_service
    if not stt_service:
        raise HTTPException(status_code=503, detail="STT service not available")

    upload_file = audio or file
    if not upload_file:
        raise HTTPException(
            status_code=422,
            detail="Missing audio file. Provide 'audio' or 'file' in multipart form data.",
        )

    # Validate content type (strip MIME parameters e.g. ;codecs=opus)
    raw_content_type = upload_file.content_type or "application/octet-stream"
    content_type = raw_content_type.split(";")[0].strip().lower()
    if content_type not in settings.allowed_audio_types:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type: {raw_content_type}. Allowed: {settings.allowed_audio_types}",
        )

    # Read and validate size
    audio_data = await upload_file.read()
    if len(audio_data) > settings.max_audio_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file too large. Max: {settings.max_audio_upload_mb} MB",
        )

    if len(audio_data) == 0:
        raise HTTPException(status_code=400, detail="Empty audio file")

    # Write to temp file for STT processing
    suffix = _get_suffix(upload_file.filename, content_type)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=suffix, delete=False, dir="/tmp"
        ) as tmp:
            tmp.write(audio_data)
            tmp_path = Path(tmp.name)

        logger.info(
            "Transcribing audio: size=%d bytes, type=%s (raw: %s)",
            len(audio_data), content_type, raw_content_type,
        )

        result = await stt_service.transcribe(tmp_path)
        return TranscriptionResult(**result)

    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink()


@router.post("/api/voice/speak")
async def speak_text(request: Request, body: SpeakRequest):
    """
    Generate speech audio from text using the TTS engine.

    Returns a WAV audio file.
    """
    tts_service = request.app.state.tts_service
    if not tts_service:
        raise HTTPException(status_code=503, detail="TTS service not available")

    try:
        t_start = time.perf_counter()
        audio_path = await tts_service.synthesize(body.text, voice=body.voice)
        tts_ms = (time.perf_counter() - t_start) * 1000

        logger.info(
            "TTS generated in %.1f ms for %d chars",
            tts_ms, len(body.text),
        )

        return FileResponse(
            path=str(audio_path),
            media_type="audio/wav",
            headers={
                "X-TTS-Latency-Ms": str(round(tts_ms, 1)),
            },
        )
    except Exception as e:
        logger.error("TTS generation failed: %s", e)
        raise HTTPException(status_code=500, detail=f"TTS error: {e}")


def _get_suffix(filename: str | None, content_type: str) -> str:
    """Determine file extension from filename or content type."""
    if filename:
        suffix = Path(filename).suffix
        if suffix:
            return suffix

    type_map = {
        "audio/webm": ".webm",
        "audio/wav": ".wav",
        "audio/wave": ".wav",
        "audio/x-wav": ".wav",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/ogg": ".ogg",
        "audio/flac": ".flac",
    }
    return type_map.get(content_type, ".webm")
