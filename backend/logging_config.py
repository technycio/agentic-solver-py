"""
Logging configuration for the agentic-py backend.

This module provides centralized logging setup to ensure consistent
logging behavior across all modules.
"""

import logging
import os
from typing import Optional
from constants import LOG_FORMAT, DEFAULT_LOG_FILE


def setup_logging(
    log_file: Optional[str] = None,
    log_level: str = "INFO",
    log_format: str = LOG_FORMAT,
    enable_console: bool = True
) -> logging.Logger:
    """
    Set up logging configuration for the application.
    
    Args:
        log_file: Path to log file (defaults to DEFAULT_LOG_FILE)
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Format string for log messages
        enable_console: Whether to also log to console
        
    Returns:
        logging.Logger: Configured logger instance
    """
    if log_file is None:
        log_file = DEFAULT_LOG_FILE
        
    # Convert string log level to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create logger
    logger = logging.getLogger("agentic_lab")
    logger.setLevel(numeric_level)
    
    # Clear any existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(log_format)
    
    # File handler
    try:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except (OSError, PermissionError) as e:
        print(f"Warning: Could not create log file {log_file}: {e}")
        print("Logging will only go to console.")
    
    # Console handler (optional)
    if enable_console:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(numeric_level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # Prevent propagation to root logger to avoid duplicate messages
    logger.propagate = False
    
    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance for a specific module.
    
    Args:
        name: Name of the module/component requesting the logger
        
    Returns:
        logging.Logger: Logger instance
    """
    if name:
        return logging.getLogger(f"agentic_lab.{name}")
    return logging.getLogger("agentic_lab")


def log_performance(operation: str, duration: float, logger: Optional[logging.Logger] = None) -> None:
    """
    Log performance metrics for operations.
    
    Args:
        operation: Name of the operation being measured
        duration: Duration in seconds
        logger: Logger instance to use (creates default if None)
    """
    if logger is None:
        logger = get_logger("performance")
    
    if duration < 1:
        duration_str = f"{duration*1000:.1f}ms"
    else:
        duration_str = f"{duration:.1f}s"
    
    logger.info(f"Performance: {operation} completed in {duration_str}")


def log_task_event(task_id: int, event: str, details: str = "", logger: Optional[logging.Logger] = None) -> None:
    """
    Log task-related events with consistent formatting.
    
    Args:
        task_id: ID of the task
        event: Type of event (started, completed, failed, etc.)
        details: Additional details about the event
        logger: Logger instance to use (creates default if None)
    """
    if logger is None:
        logger = get_logger("tasks")
    
    message = f"Task {task_id}: {event}"
    if details:
        message += f" - {details}"
    
    if event.lower() in ["failed", "error"]:
        logger.error(message)
    elif event.lower() in ["started", "processing"]:
        logger.info(message)
    elif event.lower() in ["completed", "success"]:
        logger.info(message)
    else:
        logger.debug(message)


def log_api_request(endpoint: str, method: str, status_code: int, duration: float, logger: Optional[logging.Logger] = None) -> None:
    """
    Log API request information.
    
    Args:
        endpoint: API endpoint path
        method: HTTP method
        status_code: HTTP status code
        duration: Request duration in seconds
        logger: Logger instance to use (creates default if None)
    """
    if logger is None:
        logger = get_logger("api")
    
    duration_str = f"{duration*1000:.1f}ms" if duration < 1 else f"{duration:.1f}s"
    message = f"{method} {endpoint} - {status_code} - {duration_str}"
    
    if 200 <= status_code < 300:
        logger.info(message)
    elif 400 <= status_code < 500:
        logger.warning(message)
    else:
        logger.error(message)


def log_memory_operation(operation: str, document_count: int, logger: Optional[logging.Logger] = None) -> None:
    """
    Log memory/database operations.
    
    Args:
        operation: Type of operation (add, retrieve, search, etc.)
        document_count: Number of documents involved
        logger: Logger instance to use (creates default if None)
    """
    if logger is None:
        logger = get_logger("memory")
    
    logger.info(f"Memory: {operation} operation with {document_count} document(s)")


# Initialize default logger on import
default_logger = setup_logging()