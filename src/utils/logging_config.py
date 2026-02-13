"""
Advanced logging configuration for Drone Security Agent.

This module provides comprehensive logging setup with structured output,
performance monitoring, and multiple handlers for different environments.
"""

import os
import sys
import json
import logging
import logging.handlers
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
from contextlib import contextmanager

from ..config.settings import get_settings
from ..config.constants import PROJECT_ROOT
from .helpers import ensure_path_exists, get_timestamp, get_memory_usage


class StructuredFormatter(logging.Formatter):
    """
    Custom formatter that outputs structured JSON logs.
    
    This formatter creates structured log entries with additional context
    information including timestamps, memory usage, and performance metrics.
    """
    
    def __init__(self, include_extra: bool = True):
        super().__init__()
        self.include_extra = include_extra
    
    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record as structured JSON.
        
        Args:
            record: Log record to format
            
        Returns:
            str: Formatted JSON log entry
        """
        # Base log structure
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat() + 'Z',
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add thread and process info
        if hasattr(record, 'thread') and hasattr(record, 'process'):
            log_entry.update({
                "thread_id": record.thread,
                "process_id": record.process,
            })
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": self.formatException(record.exc_info)
            }
        
        # Add extra fields if enabled
        if self.include_extra:
            # Add memory usage
            try:
                memory_info = get_memory_usage()
                log_entry["memory_mb"] = round(memory_info.get("rss_mb", 0), 2)
            except Exception:
                pass
            
            # Add custom fields from record
            for key, value in record.__dict__.items():
                if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 
                               'pathname', 'filename', 'module', 'lineno', 
                               'funcName', 'created', 'msecs', 'relativeCreated',
                               'thread', 'threadName', 'processName', 'process',
                               'getMessage', 'exc_info', 'exc_text', 'stack_info']:
                    log_entry[f"extra_{key}"] = value
        
        return json.dumps(log_entry, default=str)


class PerformanceFilter(logging.Filter):
    """
    Filter that adds performance metrics to log records.
    
    This filter enriches log records with performance information
    such as execution time and resource usage.
    """
    
    def __init__(self):
        super().__init__()
        self.start_times = {}
    
    def filter(self, record: logging.LogRecord) -> bool:
        """
        Add performance metrics to log record.
        
        Args:
            record: Log record to filter
            
        Returns:
            bool: Always True to allow all records
        """
        # Add performance context if available
        if hasattr(record, 'performance_context'):
            context = record.performance_context
            record.execution_time_ms = context.get('execution_time_ms', 0)
            record.operation = context.get('operation', 'unknown')
        
        return True


class DatabaseLogHandler(logging.Handler):
    """
    Custom log handler that writes logs to database.
    
    This handler stores log entries in the system_logs table
    for centralized log management and analysis.
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        super().__init__()
        self.db_path = db_path or get_settings().sqlite_db_path
        self.buffer = []
        self.buffer_size = 100
    
    def emit(self, record: logging.LogRecord) -> None:
        """
        Emit log record to database.
        
        Args:
            record: Log record to emit
        """
        try:
            log_entry = {
                "timestamp": get_timestamp(),
                "level": record.levelname,
                "component": record.name,
                "message": record.getMessage(),
                "context": self._extract_context(record),
                "error_code": getattr(record, 'error_code', None),
                "stack_trace": self.formatException(record.exc_info) if record.exc_info else None,
            }
            
            # Buffer log entries for batch insertion
            self.buffer.append(log_entry)
            
            if len(self.buffer) >= self.buffer_size:
                self._flush_buffer()
                
        except Exception:
            # Don't raise exceptions from logging handler
            self.handleError(record)
    
    def _extract_context(self, record: logging.LogRecord) -> Dict[str, Any]:
        """Extract context information from log record."""
        context = {}
        
        # Extract custom fields
        for key, value in record.__dict__.items():
            if key.startswith('extra_') or key in ['operation', 'frame_id', 'alert_id']:
                context[key] = value
        
        return context
    
    def _flush_buffer(self) -> None:
        """Flush buffered log entries to database."""
        if not self.buffer:
            return
        
        try:
            import sqlite3
            with sqlite3.connect(str(self.db_path)) as conn:
                cursor = conn.cursor()
                
                for entry in self.buffer:
                    cursor.execute("""
                        INSERT INTO system_logs 
                        (timestamp, level, component, message, context, error_code, stack_trace, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        entry["timestamp"],
                        entry["level"],
                        entry["component"],
                        entry["message"],
                        json.dumps(entry["context"]),
                        entry["error_code"],
                        entry["stack_trace"],
                        get_timestamp()
                    ))
                
                conn.commit()
                
        except Exception as e:
            # Log to stderr if database logging fails
            print(f"Failed to write logs to database: {e}", file=sys.stderr)
        finally:
            self.buffer.clear()
    
    def close(self) -> None:
        """Close handler and flush remaining buffer."""
        self._flush_buffer()
        super().close()


@contextmanager
def performance_context(operation: str, logger: Optional[logging.Logger] = None):
    """
    Context manager for performance logging.
    
    Args:
        operation: Name of operation being measured
        logger: Logger instance to use (default: root logger)
        
    Example:
        >>> with performance_context("frame_processing", logger):
        ...     # Code to measure
        ...     process_frame(frame_data)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    start_time = datetime.now()
    memory_before = get_memory_usage()
    
    try:
        yield
        success = True
        error_message = None
    except Exception as e:
        success = False
        error_message = str(e)
        raise
    finally:
        end_time = datetime.now()
        execution_time = (end_time - start_time).total_seconds() * 1000  # milliseconds
        memory_after = get_memory_usage()
        
        # Log performance metrics
        logger.info(
            f"Operation completed: {operation}",
            extra={
                'operation': operation,
                'execution_time_ms': execution_time,
                'memory_before_mb': memory_before.get('rss_mb', 0),
                'memory_after_mb': memory_after.get('rss_mb', 0),
                'success': success,
                'error_message': error_message,
                'performance_context': {
                    'operation': operation,
                    'execution_time_ms': execution_time,
                }
            }
        )


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    enable_console: bool = True,
    enable_json: bool = False,
    enable_database: bool = False,
    enable_performance: bool = True
) -> logging.Logger:
    """
    Set up comprehensive logging configuration.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file (default: logs/drone_agent.log)
        enable_console: Enable console logging
        enable_json: Enable JSON formatted logging
        enable_database: Enable database logging
        enable_performance: Enable performance monitoring
        
    Returns:
        logging.Logger: Configured root logger
    """
    # Create logs directory
    logs_dir = PROJECT_ROOT / "logs"
    ensure_path_exists(logs_dir)
    
    # Default log file
    if log_file is None:
        log_file = str(logs_dir / "drone_agent.log")
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        
        if enable_json:
            console_handler.setFormatter(StructuredFormatter())
        else:
            console_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            console_handler.setFormatter(console_formatter)
        
        console_handler.setLevel(getattr(logging, log_level.upper()))
        root_logger.addHandler(console_handler)
    
    # File handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    
    if enable_json:
        file_handler.setFormatter(StructuredFormatter())
    else:
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(funcName)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
    
    file_handler.setLevel(logging.DEBUG)  # Always capture all levels to file
    root_logger.addHandler(file_handler)
    
    # Database handler
    if enable_database:
        try:
            db_handler = DatabaseLogHandler()
            db_handler.setLevel(logging.INFO)  # Only log INFO and above to database
            root_logger.addHandler(db_handler)
        except Exception as e:
            print(f"Warning: Could not set up database logging: {e}", file=sys.stderr)
    
    # Performance filter
    if enable_performance:
        perf_filter = PerformanceFilter()
        for handler in root_logger.handlers:
            handler.addFilter(perf_filter)
    
    # Log successful setup
    root_logger.info(
        f"Logging configured successfully",
        extra={
            'log_level': log_level,
            'log_file': log_file,
            'console_enabled': enable_console,
            'json_enabled': enable_json,
            'database_enabled': enable_database,
            'performance_enabled': enable_performance,
        }
    )
    
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the specified name.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        logging.Logger: Logger instance
    """
    return logging.getLogger(name)


def configure_third_party_loggers():
    """Configure third-party library loggers to reduce noise."""
    # Reduce verbosity of common third-party libraries
    noisy_loggers = [
        'urllib3.connectionpool',
        'requests.packages.urllib3.connectionpool',
        'transformers.tokenization_utils',
        'transformers.configuration_utils',
        'transformers.modeling_utils',
        'PIL.PngImagePlugin',
        'matplotlib.font_manager',
    ]
    
    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)


def setup_drone_agent_logging() -> logging.Logger:
    """
    Set up logging configuration for Drone Security Agent.
    
    This function configures logging based on application settings
    and returns the root logger instance.
    
    Returns:
        logging.Logger: Configured root logger
    """
    try:
        settings = get_settings()
        
        logger = setup_logging(
            log_level=settings.log_level,
            enable_console=True,
            enable_json=settings.environment == "production",
            enable_database=settings.enable_performance_monitoring,
            enable_performance=settings.enable_performance_monitoring
        )
        
        # Configure third-party loggers
        configure_third_party_loggers()
        
        # Log application startup
        logger.info(
            f"Drone Security Agent logging initialized",
            extra={
                'app_name': settings.app_name,
                'environment': settings.environment,
                'debug_mode': settings.debug,
                'simulation_mode': settings.simulation_mode,
            }
        )
        
        return logger
        
    except Exception as e:
        # Fallback to basic logging if setup fails
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to setup advanced logging, using basic configuration: {e}")
        return logger


# Create a default logger instance
logger = get_logger(__name__)