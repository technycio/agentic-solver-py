"""
FastAPI application for the agentic-py backend.

This module provides the REST API endpoints for controlling and monitoring
the autonomous agent system with proper error handling and response models.
"""

import os
import sys
import json
import asyncio
import fcntl
import pathlib
import time
import subprocess
import signal
import shutil
from typing import List, Dict, Any, Optional, Union, cast

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, validator

from autonomous_agent import monitor_new_files, process_all_tasks, get_pending_tasks
from task_generator import generate_new_tasks
from memory import get_knowledge_graph, metadata_store, id_lookup
from config import UPLOAD_FOLDER, RESULTS_FOLDER, TASK_FILE
from logging_config import get_logger
from constants import DEFAULT_AGENT_TASK_TIMEOUT
import ascii_art

# Initialize logger
logger = get_logger("api")

# Application configuration
LOCK_PATH = str((pathlib.Path(__file__).parent / "lab_loop.lock").resolve())
INTERVAL = int(os.getenv("LAB_LOOP_INTERVAL", "5"))

# Initialize FastAPI app
app = FastAPI(
    title="AgenticPY API",
    description="API for controlling and monitoring the autonomous AI research lab",
    version="1.0.0"
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # More restrictive for production
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Global state
shutdown_event = asyncio.Event()
_lab_loop_task: Optional[asyncio.Task] = None
_singleton_lock_file = None
_startup_prompt_done = False  # Track if we've done the startup prompt
START_TIME = time.time()

# ================= Response Models =================

class BaseResponse(BaseModel):
    """Base response model for all API responses."""
    success: bool = True
    message: Optional[str] = None

class ErrorResponse(BaseResponse):
    """Error response model."""
    success: bool = False
    error: str

class TaskResponse(BaseModel):
    """Task response model."""
    id: int
    description: str
    status: str
    priority: Optional[int] = 1
    created_by: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    failed_at: Optional[str] = None
    owner: Optional[str] = None
    error: Optional[str] = None

class ConfigResponse(BaseModel):
    """Configuration response model."""
    system_brief: str
    search_floor: float
    search_window: int
    recent_docs_n: int
    ollama_model: str
    num_ctx: int
    agent_task_timeout: str
    lab_loop_interval: int

class StatusResponse(BaseModel):
    """Status response model."""
    running: bool
    last_task: Optional[TaskResponse] = None

class MemoryMetricsResponse(BaseModel):
    """Memory metrics response model."""
    memory_count: int

class TaskHistoryResponse(BaseModel):
    """Task history response model."""
    completed: List[TaskResponse]
    failed: List[TaskResponse]

# ================= Request Models =================

class SystemBriefRequest(BaseModel):
    """Request model for updating system brief."""
    system_brief: str = Field(..., min_length=1, description="New system brief")
    
    @validator('system_brief')
    def validate_system_brief(cls, v):
        if not v.strip():
            raise ValueError('System brief cannot be empty')
        return v.strip()

class SearchParamsRequest(BaseModel):
    """Request model for updating search parameters."""
    search_floor: Optional[float] = Field(None, ge=0.0, le=1.0)
    search_window: Optional[int] = Field(None, ge=1, le=100)
    recent_docs_n: Optional[int] = Field(None, ge=1, le=50)

class AddTaskRequest(BaseModel):
    """Request model for adding a manual task."""
    description: str = Field(..., min_length=1, description="Task description")
    priority: int = Field(1, ge=1, le=10, description="Task priority")
    
    @validator('description')
    def validate_description(cls, v):
        if not v.strip():
            raise ValueError('Task description cannot be empty')
        return v.strip()

# ================= Helper Functions =================

def _acquire_singleton() -> bool:
    """
    Acquire singleton lock to prevent multiple background loops.
    
    Returns:
        bool: True if lock acquired successfully, False otherwise
    """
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

def _release_singleton() -> None:
    """Release the singleton lock if held."""
    global _singleton_lock_file
    if not _singleton_lock_file:
        return

    try:
        fcntl.flock(_singleton_lock_file, fcntl.LOCK_UN)
    except (OSError, ValueError) as exc:
        logger.warning(f"Error releasing singleton lock: {exc}")
    finally:
        try:
            _singleton_lock_file.close()
        except OSError:
            pass
        _singleton_lock_file = None

async def _lab_loop() -> None:
    """Main background loop for autonomous agent operations."""
    global _lab_loop_task
    logger.info("Lab loop started")
    try:
        while not shutdown_event.is_set():
            try:
                monitor_new_files()
                await process_all_tasks()
                generate_new_tasks()
            except Exception as e:
                logger.error(f"Lab loop error: {e}")

            if shutdown_event.is_set():
                break

            try:
                await asyncio.sleep(INTERVAL)
            except asyncio.CancelledError:
                logger.info("Lab loop sleep cancelled")
                raise
    except asyncio.CancelledError:
        logger.info("Lab loop cancelled")
        raise
    finally:
        logger.info("Lab loop stopped")
        _lab_loop_task = None
        _release_singleton()


def _lab_loop_active() -> bool:
    """Return True if the background loop is currently running."""
    return _lab_loop_task is not None and not _lab_loop_task.done()


def _start_lab_loop() -> bool:
    """Start the background lab loop if it is not already running."""
    global _lab_loop_task

    if _lab_loop_active():
        logger.info("Lab loop start requested but already running")
        return False

    if not _acquire_singleton():
        logger.warning("Lab loop start requested but singleton lock unavailable")
        return False

    shutdown_event.clear()
    _lab_loop_task = asyncio.create_task(_lab_loop(), name="agentic_lab_loop")
    logger.info("Lab loop task created")
    return True


async def _stop_lab_loop(timeout: float = 15.0) -> Dict[str, Any]:
    """Stop the background lab loop, waiting up to *timeout* seconds."""
    global _lab_loop_task

    result = {"was_running": _lab_loop_active(), "timed_out": False}

    if not _lab_loop_active():
        shutdown_event.set()
        _release_singleton()
        return result

    shutdown_event.set()
    task_ref = _lab_loop_task
    if task_ref is None:
        _release_singleton()
        return result

    task = cast(asyncio.Task, task_ref)

    try:
        await asyncio.wait_for(task, timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning("Timed out waiting for lab loop to stop; cancelling task")
        result["timed_out"] = True
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            logger.info("Lab loop task cancelled")
    finally:
        _lab_loop_task = None
        _release_singleton()

    return result


def _clear_pending_tasks(states_to_clear: Optional[List[str]] = None) -> int:
    """Remove tasks with statuses in *states_to_clear* from the task file."""
    if states_to_clear is None:
        states_to_clear = ["pending", "running"]

    if not os.path.exists(TASK_FILE):
        return 0

    removed = 0
    try:
        with open(TASK_FILE, "r+", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                try:
                    tasks = json.load(f)
                    if not isinstance(tasks, list):
                        tasks = []
                except Exception:
                    tasks = []

                kept = []
                for task in tasks:
                    if task.get("status") in states_to_clear:
                        removed += 1
                        continue
                    kept.append(task)

                f.seek(0)
                f.truncate()
                json.dump(kept, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
    except OSError as exc:
        logger.error(f"Failed to clear task queue: {exc}")

    return removed


def _hard_kill_backend(process_patterns: Optional[List[str]] = None) -> None:
    """Forcefully terminate backend-related processes."""
    patterns = process_patterns or [
        "uvicorn",  # dev server
        "main_production",  # production entry
        "backend/main.py",
        "python",  # fallback for rogue workers
    ]

    pkill_path = shutil.which("pkill")
    if pkill_path:
        for pattern in patterns:
            try:
                subprocess.run([pkill_path, "-9", "-f", pattern], check=False)
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning(f"Kill switch pkill failed for pattern '{pattern}': {exc}")
    else:
        logger.warning("pkill not available; falling back to process signal termination")

    target_pids = {os.getpid(), os.getppid()}
    for pid in list(target_pids):
        if pid <= 1:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            continue
        except PermissionError as exc:  # pragma: no cover - defensive
            logger.warning(f"Permission denied killing pid {pid}: {exc}")
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(f"Unexpected error killing pid {pid}: {exc}")


async def _arm_kill_switch(delay: float = 0.5) -> None:
    """Trigger the hard kill after a short delay to allow response delivery."""
    await asyncio.sleep(delay)
    await asyncio.to_thread(_hard_kill_backend)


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


def _tasks_by_status(statuses: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Return tasks filtered by status while preserving ID order."""
    tasks = _load_tasks()
    if not statuses:
        return tasks

    status_set = set(statuses)
    return [task for task in tasks if task.get("status") in status_set]


def _task_sort_key(task: Dict[str, Any]) -> tuple:
    status = task.get("status")
    status_rank = 0 if status == "running" else 1 if status == "pending" else 2
    priority = task.get("priority")
    priority_rank = -(priority if isinstance(priority, int) else 0)
    task_id = task.get("id")
    return (status_rank, priority_rank, task_id if isinstance(task_id, int) else float("inf"))


def _queue_preview(running: List[Dict[str, Any]], pending: List[Dict[str, Any]], limit: int = 5) -> List[Dict[str, Any]]:
    combined = running + pending
    combined.sort(key=_task_sort_key)
    return combined[:limit]


def _task_history_sort_key(task: Dict[str, Any]) -> tuple:
    for field in ("completed_at", "failed_at", "started_at", "created_at"):
        stamp = task.get(field)
        if isinstance(stamp, str) and stamp:
            return (stamp, task.get("id", 0))
    return ("", task.get("id", 0))


def _sort_history(tasks: List[Dict[str, Any]], limit: int = 50) -> List[Dict[str, Any]]:
    sorted_tasks = sorted(tasks, key=_task_history_sort_key, reverse=True)
    return sorted_tasks[:limit]


async def _tasks_by_status_async(statuses: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(_tasks_by_status, statuses)




@app.get("/knowledge_graph")
async def knowledge_graph():
    return get_knowledge_graph()

@app.get("/memory_metrics")
async def memory_metrics():
    """Get memory metrics for Qdrant vector database."""
    try:
        from memory import client, COLLECTION_NAME
        collection_info = client.get_collection(COLLECTION_NAME)
        return {
            "memory_count": collection_info.points_count,
            "collection_name": COLLECTION_NAME,
            "vector_dim": 384
        }
    except Exception as e:
        logger.error(f"Error getting memory metrics: {e}")
        return {
            "memory_count": 0,
            "collection_name": "agent_memory",
            "vector_dim": 384
        }

@app.get("/status")
async def get_status():
    """Get system status."""
    tasks = _load_tasks()
    last_task = tasks[-1] if tasks else None

    try:
        pending_tasks = await get_pending_tasks()
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.error(f"Failed to read pending tasks for status endpoint: {exc}")
        pending_tasks = []

    try:
        running_tasks = await _tasks_by_status_async(["running"])
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.error(f"Failed to read running tasks for status endpoint: {exc}")
        running_tasks = []

    uptime_seconds = max(0, int(time.time() - START_TIME))
    pending_preview = pending_tasks[:5]
    queue_preview = _queue_preview(running_tasks, pending_tasks, limit=5)

    running = _lab_loop_active()
    shutdown_requested = shutdown_event.is_set()
    if running and shutdown_requested:
        loop_state = "stopping"
    elif running:
        loop_state = "running"
    elif shutdown_requested:
        loop_state = "stopped"
    else:
        loop_state = "idle"

    return {
        "running": running,
        "loop_state": loop_state,
        "shutdown_requested": shutdown_requested,
        "last_task": last_task,
        "pending_count": len(pending_tasks),
        "running_count": len(running_tasks),
        "pending_preview": pending_preview,
        "queue_preview": queue_preview,
        "uptime_seconds": uptime_seconds,
    }

# Configuration management endpoints
@app.get("/config")
async def get_config():
    """Get current system configuration"""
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
    """Update the system brief"""
    new_brief = request.get("system_brief", "")
    if not new_brief.strip():
        return {"error": "System brief cannot be empty"}
    
    # Update the runtime variable
    import agent
    agent.SYSTEM_BRIEF = new_brief
    
    # Update .env file with file locking to prevent corruption
    env_path = ".env"
    env_lines = []
    brief_updated = False
    
    # Use file locking to prevent race conditions
    import fcntl
    with open(env_path, "r+" if os.path.exists(env_path) else "w+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            # Read current content
            f.seek(0)
            for line in f:
                if line.startswith("SYSTEM_BRIEF="):
                    env_lines.append(f"SYSTEM_BRIEF={new_brief}\n")
                    brief_updated = True
                else:
                    env_lines.append(line)
            
            if not brief_updated:
                env_lines.append(f"SYSTEM_BRIEF={new_brief}\n")
            
            # Write updated content
            f.seek(0)
            f.truncate()
            f.writelines(env_lines)
            f.flush()
            os.fsync(f.fileno())
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    
    return {"success": True, "system_brief": new_brief}

@app.post("/config/search_params")
async def update_search_params(request: dict):
    """Update search parameters"""
    import agent
    
    if "search_floor" in request:
        agent.SEARCH_FLOOR = max(0.0, min(1.0, float(request["search_floor"])))
    
    if "search_window" in request:
        agent.SEARCH_WINDOW = max(1, int(request["search_window"]))
    
    if "recent_docs_n" in request:
        agent.RECENT_DOCS_N = max(1, int(request["recent_docs_n"]))
    
    return {
        "success": True,
        "search_floor": agent.SEARCH_FLOOR,
        "search_window": agent.SEARCH_WINDOW,
        "recent_docs_n": agent.RECENT_DOCS_N
    }

@app.post("/tasks/add")
async def add_manual_task(request: dict):
    """Add a manual task to the queue"""
    description = request.get("description", "").strip()
    if not description:
        return {"error": "Task description cannot be empty"}
    
    priority = request.get("priority", 1)
    
    # Add task using the same locking mechanism as task_generator
    import fcntl
    from config import TASK_FILE
    
    with open(TASK_FILE, "r+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            tasks = json.load(f)
            if not isinstance(tasks, list):
                tasks = []
        except Exception:
            tasks = []
        
        new_id = max([t.get("id", 0) for t in tasks], default=0) + 1
        new_task = {
            "id": new_id,
            "description": description,
            "status": "pending",
            "priority": priority,
            "created_by": "manual"
        }
        tasks.append(new_task)
        
        f.seek(0); f.truncate()
        json.dump(tasks, f, indent=2)
        f.flush(); os.fsync(f.fileno())
        fcntl.flock(f, fcntl.LOCK_UN)
    
    return {"success": True, "task": new_task}

@app.post("/control/stop")
async def stop_agent():
    """Stop the autonomous agent loop"""
    stop_info = await _stop_lab_loop()

    try:
        pending = await get_pending_tasks()
        pending_count = len(pending)
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.error(f"Failed to read pending tasks during stop: {exc}")
        pending_count = None

    if stop_info["was_running"]:
        message = "Agent loop stopped"
        if stop_info["timed_out"]:
            message = "Agent loop cancellation requested; stop timed out"
    else:
        message = "Agent loop already stopped"

    return {
        "success": True,
        "message": message,
        "pending_count": pending_count,
        "stop": stop_info,
        "running": _lab_loop_active(),
        "shutdown_requested": shutdown_event.is_set(),
    }


@app.post("/control/start")
async def start_agent():
    """Start the autonomous agent loop if not already running."""
    if _lab_loop_active():
        return {
            "success": True,
            "message": "Agent loop already running",
            "running": True,
            "shutdown_requested": shutdown_event.is_set(),
        }

    started = _start_lab_loop()
    if not started:
        return {
            "error": "Failed to acquire lock for agent loop",
            "running": _lab_loop_active(),
            "shutdown_requested": shutdown_event.is_set(),
        }

    return {
        "success": True,
        "message": "Agent loop started",
        "running": True,
        "shutdown_requested": shutdown_event.is_set(),
    }


@app.post("/control/restart")
async def restart_agent(request: Request):
    """Restart the autonomous agent loop"""
    payload: Dict[str, Any] = {}
    try:
        if request.headers.get("content-length"):
            payload = await request.json()
    except Exception:
        payload = {}

    drop_pending = bool(payload.get("drop_pending") or payload.get("reset_queue"))

    stop_info = await _stop_lab_loop()
    removed = _clear_pending_tasks() if drop_pending else 0

    started = _start_lab_loop()
    if not started:
        return {
            "error": "Failed to acquire lock for restart",
            "running": _lab_loop_active(),
            "shutdown_requested": shutdown_event.is_set(),
            "stop": stop_info,
            "dropped_pending": removed,
        }

    try:
        pending = await get_pending_tasks()
        pending_count = len(pending)
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.error(f"Failed to read pending tasks after restart: {exc}")
        pending_count = None

    message = "Agent loop restarted"
    if drop_pending:
        message += f" (cleared {removed} pending tasks)"

    return {
        "success": True,
        "message": message,
        "running": _lab_loop_active(),
        "shutdown_requested": shutdown_event.is_set(),
        "pending_count": pending_count,
        "stop": stop_info,
        "dropped_pending": removed,
    }


@app.post("/control/kill")
async def kill_backend():
    """Engage the hard kill switch to terminate backend processes."""
    os.environ["STOP_AGENT"] = "1"
    shutdown_event.set()
    asyncio.create_task(_arm_kill_switch())
    return {
        "success": True,
        "message": "Kill switch triggered. Backend termination in progress.",
    }


def _prompt_system_brief() -> None:
    """
    Prompt user to optionally set a custom system brief on startup.
    Runs synchronously in the terminal before the server fully starts.
    """
    global _startup_prompt_done
    
    if _startup_prompt_done:
        return
    
    _startup_prompt_done = True
    
    import agent
    from dotenv import load_dotenv
    load_dotenv()
    
    # Get current system brief from .env
    env_brief = os.getenv("SYSTEM_BRIEF", agent.SYSTEM_BRIEF)
    
    print("\n" + "="*80)
    print("🤖 SYSTEM BRIEF CONFIGURATION")
    print("="*80)
    print("\n📋 Current System Brief (from .env):")
    print("-" * 80)
    print(env_brief)
    print("-" * 80)
    
    # Check if stdin is available (not in reload mode)
    if not sys.stdin.isatty():
        print("\n⚠️  Running in non-interactive mode, using .env system brief")
        return
    
    print("\n❓ Would you like to set a custom system brief for this session?")
    print("   [y] Yes, set custom brief")
    print("   [n] No, use .env brief (default)")
    
    try:
        response = input("\nYour choice [y/n]: ").strip().lower()
        
        if response in ['y', 'yes']:
            print("\n✏️  Enter your custom system brief (press Enter when done):")
            print("-" * 80)
            custom_brief = input("> ").strip()
            
            if custom_brief:
                agent.SYSTEM_BRIEF = custom_brief
                print("-" * 80)
                print("\n✅ Custom system brief set!")
                print(f"   {custom_brief[:80]}{'...' if len(custom_brief) > 80 else ''}")
                logger.info(f"Custom system brief applied: {custom_brief[:50]}...")
            else:
                print("\n⚠️  Empty input, using .env system brief")
        else:
            print("\n✅ Using system brief from .env")
    
    except (EOFError, KeyboardInterrupt):
        print("\n\n⚠️  Prompt interrupted, using .env system brief")
    
    print("="*80 + "\n")


@app.on_event("startup")
async def startup_event():
    # Fancy startup banner in terminal
    try:
        ascii_art.print_startup_banner()
    except Exception:
        # Don't let ASCII issues block startup
        pass

    # Prompt for custom system brief (interactive)
    _prompt_system_brief()

    # Ensure runtime folders exist
    try:
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(RESULTS_FOLDER, exist_ok=True)
    except Exception:
        logger.exception("Failed to create runtime folders")
    # optional one-liner reset here if you want
    if _start_lab_loop():
        logger.info("Startup acquired singleton lock; background loop active.")
    else:
        logger.warning("Another process holds the lab_loop lock; skipping background loop.")

@app.get("/tasks_stream")
async def tasks_stream():
    """Stream live tasks via Server-Sent Events."""
    async def event_generator():
        while not shutdown_event.is_set():
            try:
                pending = await get_pending_tasks()
                yield f"data: {json.dumps(pending)}\n\n"
            except Exception as e:
                logger.error(f"Stream error: {e}")
                yield f"data: {json.dumps([])}\n\n"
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

@app.get("/healthz")
async def healthz():
    """Lightweight health check for production monitors."""
    try:
        pending = await get_pending_tasks()
        pending_count = len(pending)
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.error(f"Health check failed to read pending tasks: {exc}")
        pending_count = None

    running = _lab_loop_active()
    shutdown_requested = shutdown_event.is_set()
    if running and shutdown_requested:
        loop_state = "stopping"
    elif running:
        loop_state = "running"
    elif shutdown_requested:
        loop_state = "stopped"
    else:
        loop_state = "idle"

    return {
        "ok": True,
        "running": running,
        "loop_state": loop_state,
        "shutdown_requested": shutdown_requested,
        "pending_count": pending_count,
        "uptime_seconds": max(0, int(time.time() - START_TIME)),
    }


@app.on_event("shutdown")
async def shutdown():
    shutdown_event.set()