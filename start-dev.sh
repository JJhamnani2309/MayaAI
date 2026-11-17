#!/bin/bash
# Maya Development Startup Script

set -e

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}    Maya AI Voice Assistant - Development Environment${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

# Check Ollama
if ! command -v ollama &> /dev/null; then
    echo -e "${YELLOW}⚠ Ollama not found. Please install: https://ollama.com${NC}"
    exit 1
fi

# Check if Ollama is running
OLLAMA_PID=""
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠ Ollama is not running. Starting Ollama in background...${NC}"
    ollama serve > /dev/null 2>&1 &
    OLLAMA_PID=$!
    echo -n "Waiting for Ollama to become ready..."
    for i in {1..30}; do
        if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
            echo -e " ${GREEN}ready!${NC}"
            break
        fi
        sleep 1
        echo -n "."
    done
    if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo -e "\n${YELLOW}⚠ Could not connect to Ollama. Please run 'ollama serve' in a separate terminal.${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}✓ Ollama is running${NC}"
fi

# Check if model is available
if ! ollama list | grep -q "qwen3.5:4b"; then
    echo -e "${YELLOW}⚠ Model qwen3.5:4b not found. Pulling...${NC}"
    ollama pull qwen3.5:4b
fi
echo -e "${GREEN}✓ Model qwen3.5:4b is available${NC}"

# Semantic memory uses the fixed local SentenceTransformers model configured
# in .env. It is downloaded when first loaded; chat and lexical retrieval do
# not depend on Ollama hosting an embedding model.
echo -e "${GREEN}✓ Memory semantic model is configured separately from Ollama${NC}"

# Check Python environment (Conda or venv)
USE_CONDA=false
if command -v conda &> /dev/null; then
    USE_CONDA=true
    echo -e "${GREEN}✓ Conda is installed${NC}"
elif [ -f "$HOME/miniforge3/bin/conda" ]; then
    export PATH="$HOME/miniforge3/bin:$HOME/miniforge3/condabin:$PATH"
    USE_CONDA=true
    echo -e "${GREEN}✓ Conda found at ~/miniforge3${NC}"
elif [ -f "$HOME/anaconda3/bin/conda" ]; then
    export PATH="$HOME/anaconda3/bin:$HOME/anaconda3/condabin:$PATH"
    USE_CONDA=true
    echo -e "${GREEN}✓ Conda found at ~/anaconda3${NC}"
else
    echo -e "${YELLOW}⚠ Conda not found. Falling back to Python virtualenv (venv)${NC}"
fi

# Check Node.js
if ! command -v node &> /dev/null; then
    echo -e "${YELLOW}⚠ Node.js not found. Please install Node.js 22+${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Node.js $(node --version) is installed${NC}"

echo ""
echo -e "${BLUE}Starting services...${NC}"

# Activate python environment and start backend
echo -e "${YELLOW}Starting backend server...${NC}"
cd backend

if [ "$USE_CONDA" = true ]; then
    eval "$(conda shell.bash hook 2>/dev/null || true)"
    if ! conda env list | grep -q "maya"; then
        echo -e "${YELLOW}Creating conda environment...${NC}"
        conda env create -f environment.yml
    fi
    conda activate maya
else
    if [ ! -d ".venv" ]; then
        echo -e "${YELLOW}Creating virtualenv (.venv) in backend...${NC}"
        python3 -m venv .venv
        source .venv/bin/activate
        pip install -r requirements.txt
    else
        source .venv/bin/activate
    fi
fi

# Start backend in background
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload > ../backend.log 2>&1 &
BACKEND_PID=$!
cd ..

# Wait for backend to start
echo -e "${YELLOW}Waiting for backend to start...${NC}"
for i in {1..20}; do
    if curl -s http://127.0.0.1:8000/api/health > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Backend is running at http://127.0.0.1:8000${NC}"
        break
    fi
    sleep 1
done

# Start frontend
echo -e "${YELLOW}Starting frontend server...${NC}"
cd frontend

if [ ! -d "node_modules" ]; then
    echo -e "${YELLOW}Installing frontend dependencies...${NC}"
    npm install
fi

npm run dev > ../frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

sleep 2

echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}    Maya is ready! 🎉${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "Frontend:  ${BLUE}http://localhost:5173${NC}"
echo -e "Backend:   ${BLUE}http://127.0.0.1:8000${NC}"
echo -e "API Docs:  ${BLUE}http://127.0.0.1:8000/docs${NC}"
echo ""
echo -e "${YELLOW}📝 Showing live logs (Ollama interactions highlighted)...${NC}"
echo -e "${YELLOW}   Press Ctrl+C to stop all services${NC}"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Keep script running and handle Ctrl+C
trap "echo ''; echo -e '${YELLOW}Stopping services...${NC}'; kill $BACKEND_PID $FRONTEND_PID $OLLAMA_PID 2>/dev/null; echo -e '${GREEN}✓ All services stopped${NC}'; exit 0" INT TERM

# Tail backend logs with colored highlighting for Ollama interactions
tail -f backend.log | while IFS= read -r line; do
    # Highlight Ollama-related logs
    if echo "$line" | grep -qi "ollama\|LLM request\|model=qwen"; then
        echo -e "${BLUE}🤖 [OLLAMA]${NC} $line"
    elif echo "$line" | grep -qi "STT\|transcribe\|whisper"; then
        echo -e "${GREEN}🎤 [STT]${NC} $line"
    elif echo "$line" | grep -qi "TTS\|speak\|piper"; then
        echo -e "${YELLOW}🔊 [TTS]${NC} $line"
    elif echo "$line" | grep -qi "conversation\|chat"; then
        echo -e "${BLUE}💬 [CHAT]${NC} $line"
    elif echo "$line" | grep -qi "error\|fail"; then
        echo -e "${RED}❌ [ERROR]${NC} $line"
    else
        echo "$line"
    fi
done
