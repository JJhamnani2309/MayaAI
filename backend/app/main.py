"""
Maya AI Assistant - FastAPI Application Entry Point.

Initializes services, configures CORS, and registers API routes.
"""

import logging
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database.session import init_db
from app.services.llm.ollama import OllamaLLMService
from app.services.conversation.manager import ConversationManager
from app.services.memory.service import MemoryService

# Configure structured logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("maya")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — initialize and teardown services."""

    logger.info("=" * 60)
    logger.info("  Maya AI Assistant — Starting up")
    logger.info("=" * 60)

    # Initialize database
    await init_db()

    # Initialize core services
    app.state.llm_service = OllamaLLMService()
    app.state.conversation_manager = ConversationManager()
    app.state.memory_service = MemoryService()
    migrated_titles = await app.state.conversation_manager.migrate_legacy_titles()
    if migrated_titles:
        logger.info("Added first-message titles to %d legacy conversations", migrated_titles)

    # STT and TTS are lazily initialized (Phase 4 & 5)
    app.state.stt_service = None
    app.state.tts_service = None

    # Try to load STT service
    try:
        from app.services.stt.whisper import WhisperSTTService
        app.state.stt_service = WhisperSTTService()
        logger.info("STT service (faster-whisper) initialized")
    except ImportError:
        logger.warning("faster-whisper not installed — STT disabled")
    except Exception as e:
        logger.warning("STT initialization failed: %s", e)

    # Try to load TTS service
    try:
        from app.services.tts.piper import PiperTTSService
        app.state.tts_service = PiperTTSService()
        logger.info("TTS service (Piper) initialized")
    except ImportError:
        logger.warning("piper-tts not installed — TTS disabled")
    except Exception as e:
        logger.warning("TTS initialization failed: %s", e)

    # Health check on startup
    llm_health = await app.state.llm_service.check_health()
    if llm_health["available"]:
        logger.info("Ollama connected: %s", llm_health["detail"])
    else:
        logger.error("Ollama NOT available: %s", llm_health["detail"])

    # Existing transcripts are preserved and indexed in the background. This
    # makes pre-memory sessions searchable without slowing application startup.
    asyncio.create_task(app.state.memory_service.index_pending_conversations())

    logger.info("Maya is ready — http://%s:%d", settings.host, settings.port)
    logger.info("=" * 60)

    yield

    # Shutdown
    logger.info("Maya shutting down...")


# Create FastAPI app
app = FastAPI(
    title="Maya AI Assistant",
    description="Local voice-based conversational AI assistant",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",    # Vite dev server
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-TTS-Latency-Ms"],
)

# Register API routes
from app.api import health, chat, conversations, memory, voice  # noqa: E402

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(conversations.router)
app.include_router(memory.router)
app.include_router(voice.router)


@app.get("/")
async def root():
    """Root endpoint — redirect to docs."""
    return {
        "name": "Maya AI Assistant",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/api/health",
    }
