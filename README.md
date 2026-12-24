# Maya - Local AI Voice Assistant

<div align="center">
  <img src="https://img.shields.io/badge/Python-3.12-blue" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/React-19-61dafb" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-5.0-3178c6" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Ollama-qwen3.5:4b-000000" alt="Ollama" />
</div>

A privacy-focused AI voice assistant powered by local Ollama or 100+ cloud LLM providers via LiteLLM. Features high-quality speech processing with faster-whisper and Piper TTS. Built with FastAPI backend and React frontend.

## ✨ Features

- 🎤 **Voice Input** - High-quality speech-to-text using faster-whisper
- 🤖 **Flexible LLM** - Local (Ollama) or cloud (100+ providers via LiteLLM)
- ☁️ **Cloud Models** - OpenAI, Anthropic, Google, Cohere, Groq, Mistral, and more
- 🔊 **Natural Voice Output** - Text-to-speech with Piper TTS
- 💬 **Real-time Streaming** - Token-by-token response streaming via SSE
- 💾 **Conversation History** - SQLite-based conversation persistence
- 🎨 **Modern UI** - Beautiful, accessible interface with dark mode
- 🔒 **Privacy First** - Runs 100% local, or use cloud APIs only when you choose
- ⚡ **Optimized** - Runs efficiently on consumer hardware (16GB RAM for local mode)

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Frontend (React)                             │
│  • Voice recording (MediaRecorder API)                               │
│  • Real-time chat UI with SSE streaming                              │
│  • Audio playback (Web Audio API)                                    │
│  • Cloud API key management UI                                       │
└────────────────────────┬────────────────────────────────────────────┘
                         │ HTTP/REST + SSE
┌────────────────────────┴────────────────────────────────────────────┐
│                       Backend (FastAPI)                              │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  API Routes                                                   │   │
│  │  • /api/health  • /api/chat  • /api/voice/*                 │   │
│  │  • /api/conversations  • /api/memory                         │   │
│  └──────┬───────────────────────────────────────────────────────┘   │
│         │                                                             │
│  ┌──────┴───────────────────────────────────────────────────────┐   │
│  │  Core Services                                                │   │
│  │  ┌──────────────┐ ┌──────────────────┐ ┌──────────────────┐ │   │
│  │  │  STT Service │ │   LLM Service    │ │   TTS Service    │ │   │
│  │  │faster-whisper│ │ Ollama/LiteLLM   │ │    Piper TTS     │ │   │
│  │  │              │ │  (100+ providers)│ │                  │ │   │
│  │  └──────────────┘ └──────────────────┘ └──────────────────┘ │   │
│  │                                                               │   │
│  │  ┌────────────────────────┐  ┌─────────────────────────────┐│   │
│  │  │  Conversation Manager  │  │    Memory Service           ││   │
│  │  │  • Session tracking    │  │ • Semantic embeddings       ││   │
│  │  │  • History management  │  │ • Keyword/topic matching    ││   │
│  │  └────────────────────────┘  └─────────────────────────────┘│   │
│  └──────────────────────────┬───────────────────────────────────┘   │
│                             │                                         │
│                  ┌──────────┴──────────┐                             │
│                  │     SQLite DB       │                             │
│                  │  • Conversations    │                             │
│                  │  • Messages         │                             │
│                  │  • Memory index     │                             │
│                  └─────────────────────┘                             │
└─────────────────────────────────────────────────────────────────────┘
          │                                    │
     ┌────┴─────┐                         ┌───┴────┐
     │  Ollama  │                         │LiteLLM │
     │  (Local) │                         │(Cloud) │
     └──────────┘                         └────────┘
```

### Design Principles

**Modular Service Architecture**
- Each service (STT, TTS, LLM, Memory) is independent and pluggable
- Factory pattern for LLM services enables easy provider switching
- Services are lazily initialized for faster startup

**Privacy-First**
- Local-first: Everything runs on your machine by default
- Optional cloud: LiteLLM integration for 100+ providers when you need it
- No telemetry: Your data never leaves your control

**Real-Time Streaming**
- Server-Sent Events (SSE) for token-by-token streaming
- Async/await throughout for non-blocking operations
- Efficient memory management for long conversations

**Persistent Context**
- Conditional memory retrieval through LLM tool calling (semantic + keyword)
- Automatic memory index generation after each response
- SQLite for reliable local storage with async support

## 🚀 Quick Start

### Prerequisites

- **Python 3.12+** (for backend)
- **Node.js 22+** (for frontend)
- **Ollama** with `qwen3.5:4b` model installed
- **FFmpeg** (required by faster-whisper)
- **16GB RAM** recommended

### Method 1: Automated Setup (Recommended)

The easiest way to get started is using the automated startup script:

```bash
# Clone the repository
git clone <your-repo-url>
cd maya

# Copy environment file
cp .env.example .env

# Run the automated setup script
chmod +x start-dev.sh
./start-dev.sh
```

The script will:
- ✅ Check and start Ollama automatically
- ✅ Pull the qwen3.5:4b model if not present
- ✅ Create conda environment (or virtualenv if conda unavailable)
- ✅ Install all dependencies
- ✅ Start both backend and frontend
- ✅ Display color-coded logs with service highlights

**That's it!** Maya will be available at http://localhost:5173

Press `Ctrl+C` to stop all services gracefully.

### Method 2: Manual Setup

If you prefer to run services separately for development:

#### 1. Install Ollama and Model

```bash
# Install Ollama (if not already installed)
curl -fsSL https://ollama.com/install.sh | sh

# Pull the model
ollama pull qwen3.5:4b

# Start Ollama server
ollama serve
```

#### 2. Backend Setup

```bash
cd backend

# Create conda environment
conda env create -f environment.yml
conda activate maya

# Copy environment file
cp ../.env.example ../.env

# Start the server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend will be available at http://127.0.0.1:8000

**API Documentation**: http://127.0.0.1:8000/docs

#### 3. Frontend Setup

In a separate terminal:

```bash
cd frontend

# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Start dev server
npm run dev
```

The frontend will be available at http://localhost:5173

#### 4. Start Using Maya

1. Open http://localhost:5173 in your browser
2. Click the microphone button
3. Speak your question
4. Watch the response stream in real-time
5. Hear Maya's voice response (if auto-play is enabled)

## ☁️ Cloud Model Support (Optional)

Maya supports **100+ cloud LLM providers** through LiteLLM! Use OpenAI, Anthropic, Google, Groq, Mistral, and many more.

### Quick Setup

1. **Install LiteLLM:**
   ```bash
   cd backend
   pip install litellm
   ```

2. **Add API keys through the UI:**
   - Open Maya's sidebar (☰ button)
   - Expand "Cloud API" section
   - Click "+ Add API Key"
   - Enter your API key and model names
   - Select a model and start chatting!

**Supported providers include:** OpenAI (GPT-4), Anthropic (Claude), Google (Gemini), Cohere, Mistral AI, Groq, Together AI, Perplexity, and 90+ more.

**See [CLOUD_API_SETUP.md](CLOUD_API_SETUP.md) for detailed instructions.**

## 🧠 Persistent Memory Architecture

Maya features a sophisticated multi-layered memory system that enables context-aware conversations across sessions:

### How It Works

**1. Conversation Storage**
- Every conversation is stored as a complete session in SQLite
- Each message (user & assistant) is preserved with timestamps
- Conversations can be browsed, resumed, or deleted via the UI

**2. Memory Index Generation**
After each assistant response, Maya automatically extracts:
- **Summary**: One-line description of the conversation
- **Topics**: Comma-separated keywords for fast retrieval
- **Facts**: Important information mentioned (names, preferences, context)
- **QA Pairs**: Source-linked question/answer exchanges for reference

**3. Conditional Memory Retrieval**
Maya does not automatically add recent-session briefings to new conversations. The LLM requests persistent memory only when it needs information from earlier conversations:
- **`search_memory(query)`** searches relevant long-term memories, including personal facts, preferences, projects, decisions, and earlier answers.
- **`get_previous_session()`** retrieves the most recent previous conversation when the user explicitly asks about an earlier, last, or previous conversation. Maya exposes this tool only for those explicit temporal requests.
- Memory search uses normalized hybrid retrieval: it combines semantic similarity with lexical matches over normalized title, topic, and memory text, with topic matches receiving a separate score. If embeddings are unavailable, semantic similarity contributes zero and the same lexical/topic ranking remains active.

General knowledge and coding requests do not trigger persistent-memory retrieval. Information already present in the current conversation can be used without another memory search.

**4. Semantic Embeddings (Optional)**
Maya uses `sentence-transformers/multi-qa-MiniLM-L6-cos-v1` for semantic matching:
- Runs locally, separate from your chat model (Ollama/LiteLLM)
- Automatically downloads (~90MB) on first use to Hugging Face cache
- Enables finding contextually similar conversations, not just keyword matches

```bash
cd backend
pip install -r requirements.txt  # Includes sentence-transformers
```

**Without sentence-transformers:** Memory still works using keyword and topic matching.

### Memory Management UI

Open the **Memory** section in the sidebar to:
- 📋 View all stored memories with summaries
- 🗑️ Delete individual memories you no longer need
- 🧹 Clear the entire memory index (keeps conversation sessions)
- 🔍 See what context Maya retrieved for current chat

### Configuration

```env
# .env file
MEMORY_EMBEDDING_MODEL=sentence-transformers/multi-qa-MiniLM-L6-cos-v1
MEMORY_EMBEDDING_DEVICE=cpu           # Use 'cuda' for GPU acceleration
MEMORY_RETRIEVAL_LIMIT=5              # Max memories to retrieve per request
```

### Privacy Note

All memory is stored locally in `data/maya.db`. No external services are used for memory indexing or retrieval.

## 📦 Project Structure

```
maya/
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── api/               # API routes
│   │   │   ├── health.py      # Health check
│   │   │   ├── chat.py        # Chat with SSE streaming
│   │   │   ├── conversations.py # Conversation CRUD
│   │   │   └── voice.py       # STT and TTS endpoints
│   │   ├── services/          # Core services
│   │   │   ├── llm/           # Ollama integration
│   │   │   ├── stt/           # faster-whisper STT
│   │   │   ├── tts/           # Piper TTS
│   │   │   ├── conversation/  # Conversation manager
│   │   │   └── memory/        # Persistent memory
│   │   ├── core/              # Configuration
│   │   ├── models/            # SQLite models
│   │   ├── schemas/           # Pydantic schemas
│   │   └── database/          # Database session
│   ├── environment.yml        # Conda environment
│   └── requirements.txt       # Python dependencies
│
├── frontend/                   # React frontend
│   ├── src/
│   │   ├── components/        # React components
│   │   │   ├── ChatMessage.tsx
│   │   │   ├── Header.tsx
│   │   │   ├── MicButton.tsx
│   │   │   └── SettingsModal.tsx
│   │   ├── hooks/             # Custom hooks
│   │   │   ├── useAudioRecorder.ts
│   │   │   └── useAudioPlayer.ts
│   │   ├── services/          # API client
│   │   │   └── api.ts
│   │   ├── types/             # TypeScript types
│   │   ├── App.tsx            # Main component
│   │   └── index.css          # Tailwind styles
│   ├── package.json
│   └── README.md              # Frontend documentation
│
├── data/                       # SQLite DB and voice models
├── start-dev.sh                # Automated development startup
├── .env.example                # Environment template
├── .env                        # Environment configuration
├── CLOUD_API_SETUP.md          # Cloud LLM provider guide
└── README.md                   # This file
```

## 🔧 Configuration

### Backend (.env)

```env
# LLM - Local (Ollama)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:4b
OLLAMA_CONTEXT_LENGTH=8192
OLLAMA_TEMPERATURE=0.7

# LLM - Cloud (LiteLLM) - Configure via UI or add here
# Cloud API keys are managed through the settings UI

# Persistent Memory
MEMORY_EMBEDDING_MODEL=sentence-transformers/multi-qa-MiniLM-L6-cos-v1
MEMORY_EMBEDDING_DEVICE=cpu              # Use 'cuda' for GPU
MEMORY_RETRIEVAL_LIMIT=5                 # Max memories to retrieve

# Speech-to-Text (faster-whisper)
STT_MODEL=base                           # Options: tiny, base, small, medium, large
STT_DEVICE=cpu                           # Use 'cuda' for GPU
STT_COMPUTE_TYPE=int8                    # Options: int8, int16, float16, float32

# Text-to-Speech (Piper)
TTS_VOICE=en_US-lessac-medium
TTS_SPEAKER_ID=0
TTS_SPEECH_RATE=1.0

# Conversation
CONVERSATION_HISTORY_LIMIT=20
CONVERSATION_DB_PATH=data/maya.db

# Server
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=info

# System Prompt (optional)
SYSTEM_PROMPT=You are Maya, a helpful, concise, and friendly AI assistant.
```

### Frontend (.env)

```env
VITE_API_URL=http://127.0.0.1:8000
```

## 📊 System Requirements

### Local Mode (Ollama)

| Component | Estimated RAM | Notes |
|-----------|---------------|-------|
| Ollama + qwen3.5:4b | ~3.5 GB | Managed by Ollama |
| faster-whisper (base) | ~150 MB | CPU inference |
| Piper TTS | ~80 MB | CPU inference |
| sentence-transformers | ~400 MB | Memory embeddings (optional) |
| FastAPI + Python | ~100 MB | Backend runtime |
| React Frontend | ~200 MB | Browser memory |
| **Total** | **~4.4 GB** | Plus OS overhead |

**Recommended: 16GB RAM total** (leaves 6GB+ headroom)

> **✅ Tested Configuration:** This setup has been optimized and tested for **CPU-based** and **iGPU-based** inference on **Intel Core i5-125H Ultra** with **Intel Arc integrated graphics**. Runs efficiently without dedicated GPU.

### Cloud Mode (LiteLLM)

When using cloud providers via LiteLLM:
- **RAM requirement drops to ~1 GB** (no local LLM needed)
- Requires internet connection and API keys
- Pay-per-use pricing from your chosen provider
- Supports 100+ providers: OpenAI, Anthropic, Google, Cohere, Groq, etc.

### Hardware Acceleration

- **STT & TTS**: Can use CUDA GPU for faster processing (set `STT_DEVICE=cuda`)
- **Memory embeddings**: Can use GPU (set `MEMORY_EMBEDDING_DEVICE=cuda`)
- **CPU-only setup works perfectly** for most use cases

## 🧪 Testing

### Backend

The backend includes optional testing dependencies in `requirements.txt`:

```bash
cd backend
# Install testing dependencies
pip install pytest pytest-asyncio httpx

# Run tests (when test files are added)
pytest -v
```

### Frontend

```bash
cd frontend
npm run lint        # ESLint checks
npm run build       # TypeScript type checking
```

## 🐛 Troubleshooting

### Backend Issues

**Ollama connection failed**
```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Restart Ollama
ollama serve
```

**faster-whisper model download fails**
- Ensure internet connection for first run
- Models cache to `~/.cache/huggingface/hub/`

**Piper voice model not found**
- First synthesis downloads model to `data/piper_models/`
- Check write permissions

### Frontend Issues

**Microphone not working**
- Browser must be on HTTPS or localhost
- Check browser permissions (Settings → Microphone)
- Ensure no other app is using the microphone

**CORS errors**
- Verify backend CORS settings in `app/main.py`
- Check `VITE_API_URL` matches backend address

**No audio playback**
- Check browser audio permissions
- Verify TTS service status in Settings modal

## 📚 API Documentation

Interactive API docs (Swagger UI): http://127.0.0.1:8000/docs

### Key Endpoints

- `GET /api/health` - System health check
- `POST /api/chat` - Send message, receive SSE stream
- `POST /api/voice/transcribe` - Upload audio, get transcription
- `POST /api/voice/speak` - Send text, get audio WAV
- `GET /api/conversations` - List all conversations
- `GET /api/conversations/{id}` - Get conversation details
- `DELETE /api/conversations/{id}` - Delete conversation

## 🛠️ Tech Stack

### Backend
- **Framework**: FastAPI 0.115+ with async support
- **LLM**: 
  - Ollama Python SDK (local models)
  - LiteLLM (100+ cloud providers: OpenAI, Anthropic, Google, etc.)
- **Memory**: sentence-transformers (semantic embeddings)
- **STT**: faster-whisper (CTranslate2 optimized)
- **TTS**: piper-tts (neural TTS)
- **Database**: SQLite + aiosqlite (async operations)
- **Server**: Uvicorn (ASGI)
- **Config**: pydantic-settings

### Frontend
- **Framework**: React 19 + Vite 8
- **Language**: TypeScript 7.0
- **Styling**: Tailwind CSS v4
- **Icons**: Phosphor Icons
- **Markdown**: react-markdown with KaTeX math support
- **API**: Fetch + EventSource (SSE streaming)

---

**Built with ❤️ for privacy-conscious AI users**
