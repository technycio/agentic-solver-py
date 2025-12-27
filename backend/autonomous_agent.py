"""
Autonomous agent module for the agentic-py backend.

This module handles task processing, file ingestion, and coordination
of autonomous agent operations with proper error handling and logging.
"""

import os
import json
import asyncio
import pathlib
import fcntl
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

from file_processor import extract_text
from memory import add_to_memory, retrieve_from_memory, add_relationship, add_node
from agent import agent_response
from notifier import notify
from config import UPLOAD_FOLDER, RESULTS_FOLDER, TASK_FILE
from utils import (
    get_current_timestamp, 
    generate_worker_id,
    atomic_write_json,
    truncate_error_message,
    get_file_extension,
    ensure_directory_exists
)
from logging_config import get_logger, log_task_event, log_performance
from constants import (
    DEFAULT_AGENT_TASK_TIMEOUT,
    LEASE_TTL_SECONDS,
    FILE_PROCESSING_CHUNK_SIZE
)
import ascii_art

# Initialize logger
logger = get_logger("autonomous_agent")

# Resolve task file path
TASK_FILE = str((pathlib.Path(__file__).parent / os.path.basename(TASK_FILE)).resolve())

# Global state
PROCESSED_FILES = set()

# Async locks for thread safety
_TASKS_LOCK = asyncio.Lock()
_PROCESS_LOCK = asyncio.Lock()

# Configuration from environment
AGENT_TASK_TIMEOUT = int(os.getenv("AGENT_TASK_TIMEOUT", str(DEFAULT_AGENT_TASK_TIMEOUT)))

# Worker identity for distributed task processing
WORKER_ID = generate_worker_id()


def _read_tasks_with_lock(file_handle) -> List[Dict[str, Any]]:
    """
    Read tasks from a locked file handle.
    
    Args:
        file_handle: Open file handle with lock acquired
        
    Returns:
        List of task dictionaries
    """
    try:
        file_handle.seek(0)
        data = json.load(file_handle)
        if not isinstance(data, list):
            logger.warning("Task file contains non-list data, initializing empty list")
            data = []
        return data
    except (json.JSONDecodeError, OSError) as e:
        logger.error(f"Error reading tasks from file: {e}")
        return []


def _is_task_lease_expired(task: Dict[str, Any]) -> bool:
    """
    Check if a running task's lease has expired.
    
    Args:
        task: Task dictionary
        
    Returns:
        bool: True if lease is expired, False otherwise
    """
    if task.get("status") != "running":
        return False
        
    lease_at = task.get("lease_at")
    if not lease_at:
        return True  # No lease time means expired
        
    try:
        lease_dt = datetime.fromisoformat(lease_at.replace('Z', ''))
        now = datetime.utcnow()
        return (now - lease_dt).total_seconds() > LEASE_TTL_SECONDS
    except (ValueError, TypeError) as e:
        logger.warning(f"Invalid lease timestamp format: {lease_at}, error: {e}")
        return True


def monitor_new_files() -> None:
    """
    Monitor and process new files in the upload folder.
    
    This function scans for new files, extracts text content,
    adds it to memory, and cleans up processed files.
    """
    global PROCESSED_FILES
    
    try:
        # Ensure upload folder exists
        ensure_directory_exists(UPLOAD_FOLDER)
        
        # Get list of files in upload folder
        files = [
            f for f in os.listdir(UPLOAD_FOLDER) 
            if os.path.isfile(os.path.join(UPLOAD_FOLDER, f))
        ]
        new_files = [f for f in files if f not in PROCESSED_FILES]
        
        if not new_files:
            return
            
        logger.info(f"Found {len(new_files)} new files to process")
        
        for filename in new_files:
            try:
                _process_uploaded_file(filename)
            except Exception as e:
                logger.error(f"Failed to process file {filename}: {e}")
                # Still mark as processed to avoid repeated failures
                PROCESSED_FILES.add(filename)
                
    except OSError as e:
        logger.error(f"Error accessing upload folder {UPLOAD_FOLDER}: {e}")


def _process_uploaded_file(filename: str) -> None:
    """
    Process a single uploaded file.
    
    Args:
        filename: Name of the file to process
    """
    global PROCESSED_FILES
    
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    file_extension = get_file_extension(filename)
    
    # Extract text content
    try:
        text_content = extract_text(file_path, file_extension) or ""
    except Exception as e:
        logger.error(f"Error extracting text from {filename}: {e}")
        raise
    
    if not text_content.strip():
        logger.info(f"Skipped (no extractable text): {filename}")
        PROCESSED_FILES.add(filename)
        return
    
    # Add content to memory in chunks
    try:
        for i in range(0, len(text_content), FILE_PROCESSING_CHUNK_SIZE):
            chunk = text_content[i:i+FILE_PROCESSING_CHUNK_SIZE]
            add_to_memory(chunk, {"filename": filename, "offset": i})
        
        # Add document node to knowledge graph
        add_node(f"doc_{filename}", node_type="document", label=filename)
        
        PROCESSED_FILES.add(filename)
        logger.info(f"Successfully processed file: {filename}")
        
    except Exception as e:
        logger.error(f"Error adding {filename} to memory: {e}")
        raise
    
    # Clean up processed file
    try:
        os.remove(file_path)
        logger.info(f"Deleted processed file: {file_path}")
    except OSError as e:
        logger.warning(f"Could not delete file {file_path}: {e}")

async def _claim_next_task() -> Optional[Dict[str, Any]]:
    """
    Claim the next pending task with an exclusive file lock.
    
    This function also recovers stale 'running' tasks whose lease has expired.
    
    Returns:
        Optional[Dict]: The claimed task or None if no tasks available
    """
    async with _TASKS_LOCK:
        try:
            with open(TASK_FILE, "r+", encoding="utf-8") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                try:
                    tasks = _read_tasks_with_lock(f)
                    
                    # Recover expired running tasks
                    _recover_expired_tasks(tasks)
                    
                    # FIXED: Only block if there are valid (non-expired) running tasks by other workers
                    valid_running_tasks = [
                        t for t in tasks 
                        if t.get("status") == "running" and t.get("owner") != WORKER_ID and not _is_task_lease_expired(t)
                    ]
                    
                    if valid_running_tasks:
                        _save_tasks_to_file(f, tasks)
                        return None  # Another worker is actively processing a task
                    
                    # Find next pending task
                    pending_tasks = [
                        t for t in tasks 
                        if t.get("status") == "pending"
                    ]
                    
                    if not pending_tasks:
                        _save_tasks_to_file(f, tasks)
                        return None
                    
                    # Claim the first pending task (sorted by ID)
                    task = sorted(pending_tasks, key=lambda x: x.get("id", 0))[0]
                    task["status"] = "running"
                    task.setdefault("started_at", get_current_timestamp())
                    task["owner"] = WORKER_ID
                    task["lease_at"] = get_current_timestamp()
                    
                    _save_tasks_to_file(f, tasks)
                    return task
                    
                finally:
                    fcntl.flock(f, fcntl.LOCK_UN)
                    
        except (OSError, json.JSONDecodeError) as e:
            logger.error(f"Error claiming task: {e}")
            return None


def _recover_expired_tasks(tasks: List[Dict[str, Any]]) -> None:
    """
    Recover tasks with expired leases by marking them as pending.
    
    Args:
        tasks: List of tasks to check for expired leases
    """
    recovered_count = 0
    for task in tasks:
        if _is_task_lease_expired(task):
            task["status"] = "pending"
            task.pop("owner", None)
            task.pop("lease_at", None)
            recovered_count += 1
    
    if recovered_count > 0:
        logger.info(f"Recovered {recovered_count} expired tasks")


def _save_tasks_to_file(file_handle, tasks: List[Dict[str, Any]]) -> None:
    """
    Save tasks to file with proper flushing.
    
    Args:
        file_handle: Open file handle
        tasks: List of tasks to save
    """
    try:
        file_handle.seek(0)
        file_handle.truncate()
        json.dump(tasks, file_handle, indent=2)
        file_handle.flush()
        os.fsync(file_handle.fileno())
    except (OSError, json.JSONEncodeError) as e:
        logger.error(f"Error saving tasks to file: {e}")
        raise


async def _complete_task(task_id: int) -> None:
    """
    Mark a task as completed.
    
    Args:
        task_id: ID of the task to mark as completed
    """
    async with _TASKS_LOCK:
        try:
            with open(TASK_FILE, "r+", encoding="utf-8") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                try:
                    tasks = _read_tasks_with_lock(f)
                    task_found = False
                    
                    for task in tasks:
                        if (task.get("id") == task_id and 
                            task.get("owner") == WORKER_ID):
                            task["status"] = "completed"
                            task["completed_at"] = get_current_timestamp()
                            task.pop("owner", None)
                            task.pop("lease_at", None)
                            task_found = True
                            break
                    
                    if task_found:
                        _save_tasks_to_file(f, tasks)
                        log_task_event(task_id, "completed")
                    else:
                        logger.warning(f"Task {task_id} not found or not owned by this worker")
                        
                finally:
                    fcntl.flock(f, fcntl.LOCK_UN)
                    
        except (OSError, json.JSONDecodeError) as e:
            logger.error(f"Error completing task {task_id}: {e}")


async def _fail_task(task_id: int, error_message: str) -> None:
    """
    Mark a task as failed and requeue it.
    
    Args:
        task_id: ID of the task to mark as failed
        error_message: Error description
    """
    async with _TASKS_LOCK:
        try:
            with open(TASK_FILE, "r+", encoding="utf-8") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                try:
                    tasks = _read_tasks_with_lock(f)
                    task_found = False
                    
                    for task in tasks:
                        if (task.get("id") == task_id and 
                            task.get("owner") == WORKER_ID):
                            task["status"] = "pending"  # Requeue for retry
                            task["error"] = truncate_error_message(error_message)
                            task["failed_at"] = get_current_timestamp()
                            task.pop("owner", None)
                            task.pop("lease_at", None)
                            task_found = True
                            break
                    
                    if task_found:
                        _save_tasks_to_file(f, tasks)
                        log_task_event(task_id, "failed", error_message)
                    else:
                        logger.warning(f"Task {task_id} not found or not owned by this worker")
                        
                finally:
                    fcntl.flock(f, fcntl.LOCK_UN)
                    
        except (OSError, json.JSONDecodeError) as e:
            logger.error(f"Error failing task {task_id}: {e}")


async def get_pending_tasks() -> List[Dict[str, Any]]:
    """
    Get all pending tasks.
    
    Returns:
        List of pending task dictionaries sorted by ID
    """
    async with _TASKS_LOCK:
        try:
            with open(TASK_FILE, "r", encoding="utf-8") as f:
                fcntl.flock(f, fcntl.LOCK_SH)
                try:
                    tasks = _read_tasks_with_lock(f)
                    pending_tasks = [
                        t for t in tasks 
                        if t.get("status") == "pending"
                    ]
                    return sorted(pending_tasks, key=lambda x: x.get("id", 0))
                finally:
                    fcntl.flock(f, fcntl.LOCK_UN)
        except (OSError, json.JSONDecodeError) as e:
            logger.error(f"Error reading pending tasks: {e}")
            return []


async def process_single_task(task: Dict[str, Any]) -> None:
    """
    Process a single task by generating a response and saving results.
    
    Args:
        task: Task dictionary containing id, description, etc.
    """
    task_id = task["id"]
    task_description = task.get("description", "")
    
    log_task_event(task_id, "started", task_description)
    try:
        ascii_art.task_start(task_id, task_description)
    except Exception:
        # Fallback to plain text if ASCII fails
        print(f"\n[TASK_START] Task: #{task_id} Description: {task_description}")
    
    start_time = time.time()
    
    try:
        # Enhance task prompt to indicate this is an iterative research task
        enhanced_prompt = f"[TASK #{task_id}]\n{task_description}\n\n**Note:** This is iteration {task_id} of an ongoing research session. Provide UNIQUE, SPECIFIC insights that differ from previous tasks."
        
        # Generate response using the agent
        response = await asyncio.to_thread(agent_response, prompt=enhanced_prompt)
        
        # Log raw output for debugging
        print("[LLM_RAW_OUTPUT]\n" + response, flush=True)
        
        # Add to memory and knowledge graph
        _add_task_to_memory_and_graph(task_id, task_description, response)
        
        # Save results to file
        result_filename = await _save_task_results(task_id, response)
        
        # Log completion
        duration = time.time() - start_time
        log_performance(f"task_{task_id}_processing", duration)
        log_task_event(task_id, "completed", f"Result saved to {result_filename}")
        
        # Beautiful ASCII completion message
        try:
            ascii_art.task_complete(task_id, duration, result_filename)
        except Exception:
            # Fallback to plain text if ASCII fails
            print(f"\n[TASK_COMPLETE] Task #{task_id} completed in {duration:.1f}s")
        
        # Send notification
        try:
            notify(
                f"Task {task_id} Completed", 
                f"Result saved for task: {task_description}", 
                method="console"
            )
        except Exception as e:
            logger.warning(f"Failed to send notification for task {task_id}: {e}")
            
    except Exception as e:
        logger.error(f"Error processing task {task_id}: {e}")
        raise


def _add_task_to_memory_and_graph(task_id: int, description: str, response: str) -> None:
    """
    Add task information to memory and knowledge graph.
    
    Args:
        task_id: Task ID
        description: Task description
        response: Generated response
    """
    try:
        # Add response to memory
        add_to_memory(response, {"task_id": task_id})
        
        # Add nodes to knowledge graph
        add_node(f"task_{task_id}", node_type="task", label=description)
        add_node(f"insight_{task_id}", node_type="insight", label=f"Insight {task_id}")
        
        # Add relationship
        add_relationship(
            f"task_{task_id}", 
            f"insight_{task_id}", 
            relation_type="produces"
        )
        
    except Exception as e:
        logger.error(f"Error adding task {task_id} to memory/graph: {e}")
        # Don't re-raise as this is not critical for task completion


async def _save_task_results(task_id: int, response: str) -> str:
    """
    Save task results to a file.
    
    Args:
        task_id: Task ID
        response: Generated response to save
        
    Returns:
        str: Filename of saved results
        
    Raises:
        OSError: If file operations fail
    """
    try:
        # Ensure results folder exists
        ensure_directory_exists(RESULTS_FOLDER)
        
        # Generate filename with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        filename = f"task_{task_id:06d}_{timestamp}.txt"
        filepath = os.path.join(RESULTS_FOLDER, filename)
        
        # Write to temporary file first, then move (atomic operation)
        temp_filepath = filepath + ".tmp"
        with open(temp_filepath, "w", encoding="utf-8") as f:
            f.write(response)
            f.flush()
            os.fsync(f.fileno())
        
        os.replace(temp_filepath, filepath)
        return filename
        
    except OSError as e:
        logger.error(f"Error saving results for task {task_id}: {e}")
        raise


async def process_all_tasks() -> None:
    """
    Process all available tasks with proper error handling and timeout.
    
    This function claims the next available task and processes it with
    appropriate timeout and error handling.
    """
    async with _PROCESS_LOCK:
        task = await _claim_next_task()
        if not task:
            return  # No tasks available
        
        task_id = task["id"]
        
        try:
            # Process task with timeout
            await asyncio.wait_for(
                process_single_task(task), 
                timeout=AGENT_TASK_TIMEOUT
            )
            
            # Mark as completed
            await _complete_task(task_id)
            
        except asyncio.TimeoutError:
            error_msg = f"Task timed out after {AGENT_TASK_TIMEOUT}s"
            logger.error(f"Task {task_id}: {error_msg}")
            await _fail_task(task_id, error_msg)
            
        except Exception as e:
            error_msg = f"Task failed with error: {str(e)}"
            logger.error(f"Task {task_id}: {error_msg}")
            await _fail_task(task_id, str(e))
