"""Maya AI Assistant - Health check endpoint."""

import logging
from fastapi import APIRouter, Request

from app.schemas.schemas import HealthResponse, ServiceStatus

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    """Check the health of all Maya services."""
    llm_service = request.app.state.llm_service
    stt_service = request.app.state.stt_service
    tts_service = request.app.state.tts_service

    # Check LLM
    llm_health = await llm_service.check_health()

    # Check STT
    if stt_service:
        stt_health = await stt_service.check_health()
    else:
        stt_health = {"available": False, "detail": "STT service not initialized"}

    # Check TTS
    if tts_service:
        tts_health = await tts_service.check_health()
    else:
        tts_health = {"available": False, "detail": "TTS service not initialized"}

    overall = "ok" if llm_health["available"] else "degraded"
    if not llm_health["available"]:
        overall = "error"

    return HealthResponse(
        status=overall,
        ollama=ServiceStatus(**llm_health),
        stt=ServiceStatus(**stt_health),
        tts=ServiceStatus(**tts_health),
    )
