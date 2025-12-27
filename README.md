# Agentic AI

## Overview

---

![runtime_image_here](runtime.png)

---

- If a file is `.gitignored`, create an empty placeholder file in the corresponding location to preserve the directory structure.

```
./
├─ backend/
│   ├─ main.py                    # Development FastAPI server
│   ├─ main_production.py         # Production FastAPI server with security
│   ├─ autonomous_agent.py        # Core agent task processing logic
│   ├─ task_generator.py          # Auto-generates cybersecurity research tasks
│   ├─ agent.py                   # LLM integration (Llama API) with web search
│   ├─ memory.py                  # FAISS vector database and knowledge graph
│   ├─ file_processor.py          # File ingestion (PDF, DOCX, TXT)
│   ├─ notifier.py                # Notification system (console only)
│   ├─ config.py                  # Basic configuration
│   ├─ constants.py               # System constants and configuration
│   ├─ utils.py                   # Common utility functions
│   ├─ logging_config.py          # Centralized logging setup
│   ├─ tavily_utils.py            # Web search integration via Tavily API
│   ├─ requirements.txt           # Python dependencies
│   ├─ .env                       # Environment variables (API keys, config)
│   ├─ config.py.example          # Example configuration file
│   ├─ tasks.json                 # Task queue and history (auto-generated)
│   ├─ uploads/                   # File upload directory
│   ├─ results/                   # Generated task results
│   ├─ logs/                      # Application logs
│   ├─ vector_db.json             # Vector database storage (legacy)
│   ├─ vector_db.index            # FAISS index file
│   ├─ vector_db_meta.json        # Vector database metadata
│   ├─ vector_db_ids.json         # Vector database ID mappings
│   ├─ lab_loop.lock              # Process lock file
│   └─ agentic_lab.log            # Main application log
├─ frontend/
│   ├─ package.json               # Node.js dependencies and scripts
│   ├─ vite.config.ts             # Vite build configuration
│   ├─ tsconfig.json              # TypeScript configuration
│   ├─ eslint.config.js           # ESLint configuration
│   ├─ .env*                      # Environment files for different modes
│   ├─ dist/                      # Built frontend files
│   └─ src/
│       ├─ App.tsx                # Root React component
│       ├─ main.tsx               # React application entry point
│       ├─ Dashboard.tsx          # Main dashboard container
│       ├─ KnowledgeGraph.tsx     # Interactive knowledge graph visualization
│       ├─ index.css              # Global styles
│       └─ components/
│           ├─ SystemControl.tsx   # Agent control and configuration
│           ├─ LiveTasks.tsx       # Real-time task monitoring
│           ├─ TaskHistory.tsx     # Historical task results
│           ├─ MemoryStats.tsx     # Memory/knowledge base metrics
│           ├─ StatusCard.tsx      # System status display
│           ├─ ConfigBar.tsx       # API configuration controls
│           ├─ ConnectionHints.tsx # Connection troubleshooting help
│           ├─ CollapsibleSection.tsx # Reusable UI component
│           └─ utils.ts            # Frontend utility functions
├─ DEPLOYMENT.md                  # Production deployment guide
└─ README.md
```

This package provides a **fully autonomous AI cybersecurity research lab** with:

- **Autonomous Task Processing**: Single-threaded task execution with worker process locking
- **Self-Generating Research Tasks**: Auto-generates cybersecurity threat research tasks 
- **LLM Integration**: Uses Llama API (3.3-70B-Instruct) for task processing
- **Web Search Integration**: Tavily API integration for real-time threat intelligence
- **File Ingestion & Vector Memory**: FAISS-based vector database with PDF/DOCX/TXT processing
- **Knowledge Graph**: Dynamic relationship mapping between tasks, insights, and documents
- **Persistent Storage**: Task history, results, and memory stored in JSON and FAISS formats
- **Console Notifications**: Real-time task completion notifications (email/Slack not implemented)
- **Comprehensive Logging**: Structured logging with performance metrics
- **Live React Dashboard** featuring:
  - **Real-time Task Monitor**: Auto-scrolling live task queue with SSE streaming
  - **System Control Panel**: Agent start/stop, configuration management, manual task addition
  - **Task History**: Completed and failed task results with filtering
  - **Memory Statistics**: Vector database metrics and recent document ingestion
  - **Interactive Knowledge Graph**: Force-directed graph visualization of knowledge relationships
  - **System Status**: Current agent state and last processed task
  - **Configuration Management**: Real-time system brief and search parameter updates

---

> ⚠️ **Kill Switch Notice**  
> **UPDATE:** Use `pkill -9 -f uvicorn` or `pkill -9 -f python`.  
> If the backend server goes rogue and respawns endlessly despite `kill -9 <PIDs>`, a kill switch is built into the autonomous loop.  
> Run this inside `backend/` (where the server is running):
>
> ```bash
> export STOP_AGENT=1
> ```
>
> Then stop Python:
>
> ```bash
> pkill -f python
> ```
>
> Congratulations—you’ve saved the system!

---

## Setup

### Prerequisites

- Python 3.13+
- Node.js 18+ and npm
- API Keys:
  - **Llama API Key** (required) - Get from [llama.com](https://llama.com)
  - **Tavily API Key** (required for web search) - Get from [tavily.com](https://tavily.com)
  - **OpenAI API Key** (optional, for embeddings) - Get from [openai.com](https://openai.com)

### Quick Start

#### Frontend Setup

> Runs on `localhost:5173`

```bash
cd frontend
npm i
npm run dev
```

#### Backend Setup

> Runs on `localhost:8000`

---


```bash
cd backend   # in a new terminal

# follow the .example files to populate .env and config.py
# leave tasks.json empty when initializing
touch tasks.json .env config.py
mkdir uploads results

pip install -r requirements.txt

echo "[]" > tasks.json

uvicorn main:app --reload
```

For reruns after initial setup:
Recommended: clear all files and logs before,

> Warning: save any past results before wiping the dir

```bash
python -c 'import json; json.dump([], open("tasks.json", "w"))'
python -c 'open("lab_loop.lock", "w")'

rm -f ./results/*

uvicorn main:app --reload
```

#### Access the Application

Open http://localhost:5173 in your browser. The React dashboard will connect to the backend API at http://localhost:8000.

### Configuration

The backend uses environment variables defined in `backend/.env`. Key settings include:

```bash
# LLM Configuration (Llama API - REQUIRED)
OLLAMA_API_KEY=your_llama_api_key_here
OLLAMA_URL=https://api.llama.com/v1/chat/completions
OLLAMA_MODEL=Llama-3.3-70B-Instruct

# Web Search (Tavily - REQUIRED for web search functionality)
TAVILY_API_KEY=your_tavily_api_key_here

# Optional: OpenAI for better embeddings (fallback uses sentence-transformers)
OPENAI_API_KEY=your_openai_api_key_here

# System Configuration
SYSTEM_BRIEF="You are an AI research assistant focused on analyzing emerging technologies and market trends."
AGENT_TASK_TIMEOUT=900  # 15 minutes per task
LAB_LOOP_INTERVAL=5     # Check for new tasks every 5 seconds
```

---

## API Endpoints

The backend provides a REST API with the following endpoints:

### Task Management
- `GET /tasks_stream` - Server-Sent Events stream of pending tasks
- `GET /tasks_history` - Get completed and failed task history
- `POST /tasks/add` - Add a manual task to the queue

### System Control
- `GET /status` - Get current system status and last task
- `POST /control/stop` - Stop the autonomous agent
- `POST /control/restart` - Restart the autonomous agent

### Configuration
- `GET /config` - Get current system configuration
- `POST /config/system_brief` - Update the system brief
- `POST /config/search_params` - Update search parameters

### Memory & Knowledge
- `GET /memory_recent?n=5` - Get recent memory entries
- `GET /memory_metrics` - Get vector database metrics
- `GET /knowledge_graph` - Get knowledge graph data for visualization

## Production Deployment

For production deployment on cloud platforms:

1. **Manual deployment** - See `DEPLOYMENT.md` for comprehensive production setup guide
2. **Automated deployment** - Use `deploy-to-linode.sh` for Linode VPS deployment

The project includes production-ready features:
- Production FastAPI server (`main_production.py`) with security headers
- Rate limiting and CORS protection
- Health checks and monitoring
- SSL/TLS support with Let's Encrypt

---

### Open Source ❤️

Made with love, please use this with pure intent.
If you improve this project, please lmk at [TechNYC.io](https://TechNYC.io).
