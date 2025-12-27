"""
Production-ready FastAPI application for the agentic-py backend.

This module provides the REST API endpoints for controlling and monitoring
the autonomous agent system with enhanced security, logging, and monitoring.
"""

import os
import json
import asyncio
import fcntl
import pathlib
import time
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, validator
import uvicorn
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from autonomous_agent import monitor_new_files, process_all_tasks, get_pending_tasks
from task_generator import generate_new_tasks
from memory import metadata_store, id_lookup, get_knowledge_graph
from config import UPLOAD_FOLDER, RESULTS_FOLDER, TASK_FILE
from utils import ensure_directory_exists, safe_json_loads, truncate_error_message
from logging_config import get_logger, log_api_request
from constants import DEFAULT_AGENT_TASK_TIMEOUT

# Initialize logger
logger = get_logger("api")

# Configuration
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Security
security = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "development-key-change-in-production")

# CORS configuration
CORS_ORIGINS = os.getenv("CORS_ORIGINS", '["http://localhost:3000","http://localhost:5173"]')
try:
    CORS_ORIGINS = json.loads(CORS_ORIGINS)
except json.JSONDecodeError:
    CORS_ORIGINS = ["http://localhost:3000", "http://localhost:5173"]

# Rate limiting
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))

# Application state
shutdown_event = asyncio.Event()
startup_time = time.time()
request_count = 0
_singleton_lock_file = None

# Lock configuration
LOCK_PATH = str((pathlib.Path(__file__).parent / "lab_loop.lock").resolve())
INTERVAL = int(os.getenv("LAB_LOOP_INTERVAL", "10"))

# Request rate limiting storage
request_timestamps = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management."""
    # Startup
    logger.info(f"Starting AgenticPY API in {ENVIRONMENT} mode")
    
    # Create necessary directories
    try:
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(RESULTS_FOLDER, exist_ok=True)
        logger.info("Runtime directories created")
    except Exception as e:
        logger.error(f"Failed to create runtime directories: {e}")
    
    # Start background tasks
    if _acquire_singleton():
        asyncio.create_task(_lab_loop())
        logger.info("Background agent loop started")
    else:
        logger.warning("Another process holds the lab_loop lock")
    
    yield
    
    # Shutdown
    logger.info("Shutting down AgenticPY API")
    shutdown_event.set()
    if _singleton_lock_file:
        _singleton_lock_file.close()

# Initialize FastAPI app with lifespan
app = FastAPI(
    title="AgenticPY API",
    description="Production API for autonomous AI research lab",
    version="1.0.0",
    docs_url="/docs" if ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if ENVIRONMENT != "production" else None,
    lifespan=lifespan
)

# Middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    global request_count
    start_time = time.time()
    request_count += 1
    
    response = await call_next(request)
    process_time = time.time() - start_time
    
    logger.info(f"{request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s")
    return response

# Security middleware for production
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if ENVIRONMENT == "production":
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# Rate limiting middleware
@app.middleware("http")
async def rate_limiting(request: Request, call_next):
    client_ip = request.client.host
    current_time = time.time()
    
    # Clean old timestamps
    if client_ip in request_timestamps:
        request_timestamps[client_ip] = [
            timestamp for timestamp in request_timestamps[client_ip]
            if current_time - timestamp < 60  # Keep last 60 seconds
        ]
    else:
        request_timestamps[client_ip] = []
    
    # Check rate limit
    if len(request_timestamps[client_ip]) >= RATE_LIMIT_PER_MINUTE:
        return JSONResponse(
            status_code=429,
            content={"error": "Rate limit exceeded"}
        )
    
    request_timestamps[client_ip].append(current_time)
    return await call_next(request)

# ================= Response Models =================
class BaseResponse(BaseModel):
    """Base response model for all API responses."""
    success: bool = True
    message: Optional[str] = None
    timestamp: Optional[str] = None

class ErrorResponse(BaseResponse):
    """Error response model."""
    success: bool = False
    error: str

class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    uptime: float
    environment: str
    requests_processed: int

# ================= Helper Functions =================
def _acquire_singleton() -> bool:
    """Acquire singleton lock to prevent multiple background loops."""
    global _singleton_lock_file
    try:
        _singleton_lock_file = open(LOCK_PATH, "w")
        fcntl.flock(_singleton_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _singleton_lock_file.write(str(os.getpid()))
        _singleton_lock_file.flush()
        os.fsync(_singleton_lock_file.fileno())
        return True
    except (BlockingIOError, OSError) as e:
        logger.warning(f"Could not acquire singleton lock: {e}")
        if _singleton_lock_file:
            _singleton_lock_file.close()
        return False

async def _lab_loop() -> None:
    """Main background loop for autonomous agent operations."""
    logger.info("Lab loop started")
    while not shutdown_event.is_set():
        try:
            monitor_new_files()
            await process_all_tasks()
            generate_new_tasks()
        except Exception as e:
            logger.error(f"Lab loop error: {e}")
        
        if not shutdown_event.is_set():
            await asyncio.sleep(INTERVAL)
    
    logger.info("Lab loop stopped")

def _load_tasks() -> List[Dict[str, Any]]:
    """Load tasks from the task file."""
    try:
        if not os.path.exists(TASK_FILE):
            return []
        
        with open(TASK_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
            
    except (json.JSONDecodeError, OSError) as e:
        logger.error(f"Error loading tasks: {e}")
        return []

# ================= API Endpoints =================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint for monitoring."""
    return HealthResponse(
        status="healthy",
        uptime=time.time() - startup_time,
        environment=ENVIRONMENT,
        requests_processed=request_count
    )

@app.get("/ready")
async def readiness_check():
    """Readiness check for load balancers."""
    # Check if essential services are available
    try:
        # Test file system access
        test_file = pathlib.Path(UPLOAD_FOLDER) / "test_write.tmp"
        test_file.write_text("test")
        test_file.unlink()
        
        return {"status": "ready"}
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        raise HTTPException(status_code=503, detail="Service not ready")

@app.get("/tasks_stream")
async def tasks_stream():
    """Stream live tasks via Server-Sent Events."""
    async def event_generator():
        while not shutdown_event.is_set():
            try:
                pending = await get_pending_tasks()
                yield f"data: {json.dumps(pending)}\\n\\n"
            except Exception as e:
                logger.error(f"Stream error: {e}")
                yield f"data: {json.dumps([])}\\n\\n"
            await asyncio.sleep(5)
    
    return StreamingResponse(
        event_generator(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )

@app.get("/tasks_history")
async def tasks_history():
    """Get task history."""
    tasks = _load_tasks()
    completed = [t for t in tasks if t.get("status") == "completed"]
    failed = [t for t in tasks if t.get("status") == "failed" or "error" in t]
    return {"completed": completed, "failed": failed}

@app.get("/memory_recent")
async def memory_recent(n: int = 5):
    """Get recent memory items."""
    recent_ids = id_lookup[-n:] if n > 0 else []
    return [{"id": doc_id, **metadata_store[doc_id]} for doc_id in recent_ids]

@app.get("/memory_metrics")
async def memory_metrics():
    """Get memory metrics."""
    return {"memory_count": len(id_lookup)}

@app.get("/status")
async def status():
    """Get system status."""
    tasks = _load_tasks()
    last_task = tasks[-1] if tasks else None
    return {"running": not shutdown_event.is_set(), "last_task": last_task}

@app.get("/knowledge_graph")
async def knowledge_graph():
    """Get knowledge graph data."""
    return get_knowledge_graph()

@app.get("/config")
async def get_config():
    """Get current system configuration."""
    import agent
    return {
        "system_brief": agent.SYSTEM_BRIEF,
        "search_floor": agent.SEARCH_FLOOR,
        "search_window": agent.SEARCH_WINDOW,
        "recent_docs_n": agent.RECENT_DOCS_N,
        "ollama_model": agent.OLLAMA_MODEL,
        "num_ctx": agent.NUM_CTX,
        "agent_task_timeout": os.getenv("AGENT_TASK_TIMEOUT", "900"),
        "lab_loop_interval": INTERVAL
    }

@app.post("/config/system_brief")
async def update_system_brief(request: dict):
    """Update the system brief."""
    new_brief = request.get("system_brief", "")
    if not new_brief.strip():
        raise HTTPException(status_code=400, detail="System brief cannot be empty")
    
    # Update the runtime variable
    import agent
    agent.SYSTEM_BRIEF = new_brief
    logger.info(f"System brief updated: {new_brief[:100]}...")
    
    return {"success": True, "system_brief": new_brief}

@app.post("/control/stop")
async def stop_agent():
    """Stop the autonomous agent loop."""
    shutdown_event.set()
    logger.info("Agent loop stop requested")
    return {"success": True, "message": "Agent loop stopping..."}

@app.post("/control/restart")
async def restart_agent():
    """Restart the autonomous agent loop."""
    if shutdown_event.is_set():
        shutdown_event.clear()
        if _acquire_singleton():
            asyncio.create_task(_lab_loop())
            logger.info("Agent loop restarted")
            return {"success": True, "message": "Agent loop restarted"}
        else:
            raise HTTPException(status_code=409, detail="Another process holds the lock")
    return {"success": True, "message": "Agent loop already running"}

# Production-only endpoints
if ENVIRONMENT == "production":
    @app.get("/metrics")
    async def metrics():
        """Prometheus-style metrics endpoint."""
        uptime = time.time() - startup_time
        return f"""
# HELP agentic_uptime_seconds Total uptime in seconds
# TYPE agentic_uptime_seconds counter
agentic_uptime_seconds {uptime}

# HELP agentic_requests_total Total number of requests
# TYPE agentic_requests_total counter
agentic_requests_total {request_count}

# HELP agentic_memory_items Current number of memory items
# TYPE agentic_memory_items gauge
agentic_memory_items {len(id_lookup)}

# HELP agentic_agent_running Whether the agent loop is running
# TYPE agentic_agent_running gauge
agentic_agent_running {int(not shutdown_event.is_set())}
        """.strip()

if __name__ == "__main__":
    # Production server configuration
    uvicorn.run(
        "main_production:app",
        host=API_HOST,
        port=API_PORT,
        log_level=LOG_LEVEL.lower(),
        access_log=True,
        reload=False,
        workers=1 if ENVIRONMENT == "production" else None,
        loop="uvloop" if ENVIRONMENT == "production" else "auto",
    )