"""
Utility functions for the agentic-py backend.

This module contains common utility functions to reduce code duplication
and improve maintainability across the codebase.
"""

import os
import json
import time
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from constants import ERROR_MESSAGE_MAX_LENGTH


def get_current_timestamp() -> str:
    """
    Get the current UTC timestamp in ISO format.
    
    Returns:
        str: Current timestamp in ISO format with 'Z' suffix
    """
    return datetime.utcnow().isoformat() + "Z"


def generate_worker_id() -> str:
    """
    Generate a unique worker ID for task processing.
    
    Returns:
        str: Unique worker ID combining process ID and UUID
    """
    return f"{os.getpid()}-{uuid.uuid4().hex[:6]}"


def atomic_write_json(file_path: str, data: List[Dict[str, Any]]) -> None:
    """
    Atomically write JSON data to a file using a temporary file.
    
    This ensures data integrity by writing to a temporary file first,
    then replacing the original file.
    
    Args:
        file_path: Path to the target file
        data: Data to write as JSON
    """
    temp_path = f"{file_path}.tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, file_path)
    except Exception as e:
        # Clean up temporary file if it exists
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise e


def calculate_retry_delay(attempt: int, min_delay: int = 2, max_delay: int = 6) -> int:
    """
    Calculate exponential backoff delay for retries.
    
    Args:
        attempt: Current attempt number (1-based)
        min_delay: Minimum delay in seconds
        max_delay: Maximum delay in seconds
        
    Returns:
        int: Delay in seconds, capped at max_delay
    """
    return min(min_delay * attempt, max_delay)


def normalize_string_for_comparison(text: str) -> str:
    """
    Normalize a string for comparison by removing special characters.
    
    Args:
        text: Input text to normalize
        
    Returns:
        str: Normalized text with only alphanumeric characters and spaces
    """
    import re
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def truncate_error_message(error_message: str, max_length: int = ERROR_MESSAGE_MAX_LENGTH) -> str:
    """
    Truncate error message to a reasonable length.
    
    Args:
        error_message: Full error message
        max_length: Maximum allowed length
        
    Returns:
        str: Truncated error message
    """
    if not error_message:
        return ""
    
    # Get the last line of the error (usually most relevant)
    last_line = error_message.splitlines()[-1]
    return last_line[:max_length]


def safe_json_loads(json_string: str) -> Optional[Dict[str, Any]]:
    """
    Safely parse JSON string, extracting JSON from mixed content.
    
    Args:
        json_string: String that may contain JSON
        
    Returns:
        Optional[Dict]: Parsed JSON data or None if parsing fails
    """
    try:
        # First try direct parsing
        return json.loads(json_string.strip())
    except json.JSONDecodeError:
        # Try to extract JSON substring
        start = json_string.find("{")
        end = json_string.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(json_string[start:end])
            except json.JSONDecodeError:
                pass
    return None


def ensure_directory_exists(directory_path: str) -> None:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        directory_path: Path to the directory
    """
    try:
        os.makedirs(directory_path, exist_ok=True)
    except OSError as e:
        raise OSError(f"Failed to create directory {directory_path}: {e}")


def get_file_extension(filename: str) -> str:
    """
    Get the file extension from a filename.
    
    Args:
        filename: Name of the file
        
    Returns:
        str: File extension in lowercase, or empty string if no extension
    """
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[-1].lower()


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to a human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        str: Formatted duration string
    """
    if seconds < 1:
        return f"{seconds*1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds // 60
        remaining_seconds = seconds % 60
        return f"{minutes:.0f}m {remaining_seconds:.0f}s"
    else:
        hours = seconds // 3600
        remaining_minutes = (seconds % 3600) // 60
        return f"{hours:.0f}h {remaining_minutes:.0f}m"


def log_with_prefix(message: str, prefix: str = "") -> None:
    """
    Print a message with optional prefix and flush immediately.
    
    Args:
        message: Message to log
        prefix: Optional prefix for the message
    """
    full_message = f"[{prefix}] {message}" if prefix else message
    print(full_message, flush=True)


def validate_json_response_format(data: Dict[str, Any], required_fields: List[str]) -> bool:
    """
    Validate that a JSON response contains required fields.
    
    Args:
        data: JSON data to validate
        required_fields: List of required field names
        
    Returns:
        bool: True if all required fields are present
    """
    return all(field in data for field in required_fields)