"""
Helper utility functions for Drone Security Agent.

This module provides general-purpose utility functions for file handling,
data processing, formatting, and common operations.
"""

import os
import time
import hashlib
import functools
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, Callable, TypeVar
from datetime import datetime, timedelta
import logging

from .exceptions import DroneAgentException

logger = logging.getLogger(__name__)

# Type variable for generic functions
T = TypeVar('T')


def ensure_path_exists(path: Union[str, Path]) -> Path:
    """
    Ensure that a directory path exists, creating it if necessary.
    
    Args:
        path: Directory path to ensure exists
        
    Returns:
        Path: Path object for the directory
        
    Raises:
        PermissionError: If unable to create directory
        OSError: If directory creation fails
        
    Example:
        >>> path = ensure_path_exists("data/models")
        >>> print(path.exists())
        True
    """
    path_obj = Path(path)
    
    try:
        path_obj.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Ensured directory exists: {path_obj}")
        return path_obj
    except (PermissionError, OSError) as e:
        logger.error(f"Failed to create directory {path_obj}: {e}")
        raise


def get_file_size(file_path: Union[str, Path]) -> int:
    """
    Get file size in bytes.
    
    Args:
        file_path: Path to file
        
    Returns:
        int: File size in bytes
        
    Raises:
        FileNotFoundError: If file does not exist
        OSError: If unable to access file
    """
    path_obj = Path(file_path)
    
    if not path_obj.exists():
        raise FileNotFoundError(f"File not found: {path_obj}")
    
    return path_obj.stat().st_size


def format_file_size(size_bytes: int) -> str:
    """
    Format file size in human-readable format.
    
    Args:
        size_bytes: Size in bytes
        
    Returns:
        str: Formatted size string
        
    Example:
        >>> format_file_size(1024)
        '1.0 KB'
        >>> format_file_size(1048576)
        '1.0 MB'
    """
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB", "PB"]
    i = int(math.floor(math.log(size_bytes, 1024)))
    p = math.pow(1024, i)
    s = round(size_bytes / p, 1)
    
    return f"{s} {size_names[i]}"


def format_duration(seconds: float) -> str:
    """
    Format duration in human-readable format.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        str: Formatted duration string
        
    Example:
        >>> format_duration(65.5)
        '1m 5.5s'
        >>> format_duration(3661)
        '1h 1m 1s'
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    
    minutes = int(seconds // 60)
    remaining_seconds = seconds % 60
    
    if minutes < 60:
        return f"{minutes}m {remaining_seconds:.1f}s"
    
    hours = int(minutes // 60)
    remaining_minutes = minutes % 60
    
    if hours < 24:
        return f"{hours}h {remaining_minutes}m {remaining_seconds:.0f}s"
    
    days = int(hours // 24)
    remaining_hours = hours % 24
    
    return f"{days}d {remaining_hours}h {remaining_minutes}m"


def sanitize_filename(filename: str, max_length: int = 255) -> str:
    """
    Sanitize filename for safe file system usage.
    
    Args:
        filename: Original filename
        max_length: Maximum filename length
        
    Returns:
        str: Sanitized filename
        
    Example:
        >>> sanitize_filename("My File: with <bad> chars.txt")
        'My_File_with_bad_chars.txt'
    """
    import re
    
    # Remove or replace invalid characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    
    # Remove multiple underscores
    sanitized = re.sub(r'_+', '_', sanitized)
    
    # Trim and ensure length limit
    sanitized = sanitized.strip('_')[:max_length]
    
    # Ensure not empty
    if not sanitized:
        sanitized = "unnamed_file"
    
    return sanitized


def retry_with_backoff(
    max_retries: int = 3,
    backoff_factor: float = 2.0,
    initial_delay: float = 1.0,
    exceptions: tuple = (Exception,)
) -> Callable:
    """
    Decorator for retrying functions with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        backoff_factor: Multiplier for delay between retries
        initial_delay: Initial delay in seconds
        exceptions: Tuple of exceptions to catch and retry
        
    Returns:
        Callable: Decorated function with retry logic
        
    Example:
        >>> @retry_with_backoff(max_retries=3, exceptions=(ConnectionError,))
        >>> def unreliable_function():
        ...     # Function that might fail
        ...     pass
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            delay = initial_delay
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        time.sleep(delay)
                        delay *= backoff_factor
                    else:
                        logger.error(
                            f"All {max_retries + 1} attempts failed for {func.__name__}: {e}"
                        )
                        raise
            
            if last_exception:
                raise last_exception
        
        return wrapper
    return decorator


def calculate_hash(data: Union[str, bytes], algorithm: str = "md5") -> str:
    """
    Calculate hash of data.
    
    Args:
        data: Data to hash
        algorithm: Hash algorithm (md5, sha1, sha256)
        
    Returns:
        str: Hexadecimal hash string
        
    Example:
        >>> calculate_hash("hello world")
        '5d41402abc4b2a76b9719d911017c592'
    """
    if isinstance(data, str):
        data = data.encode('utf-8')
    
    hash_func = hashlib.new(algorithm)
    hash_func.update(data)
    return hash_func.hexdigest()


def get_timestamp() -> str:
    """
    Get current timestamp in ISO format.
    
    Returns:
        str: Current timestamp in ISO format
        
    Example:
        >>> timestamp = get_timestamp()
        >>> print(timestamp)
        '2025-01-01T12:00:00.123456Z'
    """
    return datetime.utcnow().isoformat() + 'Z'


def parse_timestamp(timestamp_str: str) -> datetime:
    """
    Parse timestamp string to datetime object.
    
    Args:
        timestamp_str: Timestamp string in ISO format
        
    Returns:
        datetime: Parsed datetime object
        
    Raises:
        ValueError: If timestamp format is invalid
    """
    try:
        # Handle Z suffix for UTC
        if timestamp_str.endswith('Z'):
            timestamp_str = timestamp_str[:-1] + '+00:00'
        
        return datetime.fromisoformat(timestamp_str)
    except ValueError as e:
        raise ValueError(f"Invalid timestamp format: {timestamp_str}") from e


def time_ago(timestamp: Union[str, datetime]) -> str:
    """
    Get human-readable time ago string.
    
    Args:
        timestamp: Timestamp string or datetime object
        
    Returns:
        str: Human-readable time ago string
        
    Example:
        >>> time_ago("2025-01-01T11:58:00Z")
        '2 minutes ago'
    """
    if isinstance(timestamp, str):
        timestamp = parse_timestamp(timestamp)
    
    now = datetime.utcnow()
    if timestamp.tzinfo is not None:
        now = now.replace(tzinfo=timestamp.tzinfo)
    
    diff = now - timestamp
    seconds = diff.total_seconds()
    
    if seconds < 60:
        return f"{int(seconds)} seconds ago"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds // 3600)
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    else:
        days = int(seconds // 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"


def chunk_list(lst: List[T], chunk_size: int) -> List[List[T]]:
    """
    Split list into chunks of specified size.
    
    Args:
        lst: List to chunk
        chunk_size: Size of each chunk
        
    Returns:
        List[List[T]]: List of chunks
        
    Example:
        >>> chunk_list([1, 2, 3, 4, 5], 2)
        [[1, 2], [3, 4], [5]]
    """
    chunks = []
    for i in range(0, len(lst), chunk_size):
        chunks.append(lst[i:i + chunk_size])
    return chunks


def flatten_dict(
    d: Dict[str, Any], 
    parent_key: str = '', 
    separator: str = '.'
) -> Dict[str, Any]:
    """
    Flatten nested dictionary.
    
    Args:
        d: Dictionary to flatten
        parent_key: Parent key for nested keys
        separator: Separator for nested keys
        
    Returns:
        Dict[str, Any]: Flattened dictionary
        
    Example:
        >>> flatten_dict({"a": {"b": {"c": 1}}})
        {'a.b.c': 1}
    """
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{separator}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, separator).items())
        else:
            items.append((new_key, v))
    return dict(items)


def deep_merge_dicts(dict1: Dict[str, Any], dict2: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deep merge two dictionaries.
    
    Args:
        dict1: First dictionary
        dict2: Second dictionary (takes precedence)
        
    Returns:
        Dict[str, Any]: Merged dictionary
        
    Example:
        >>> d1 = {"a": {"b": 1}, "c": 2}
        >>> d2 = {"a": {"d": 3}, "e": 4}
        >>> deep_merge_dicts(d1, d2)
        {'a': {'b': 1, 'd': 3}, 'c': 2, 'e': 4}
    """
    result = dict1.copy()
    
    for key, value in dict2.items():
        if (key in result and 
            isinstance(result[key], dict) and 
            isinstance(value, dict)):
            result[key] = deep_merge_dicts(result[key], value)
        else:
            result[key] = value
    
    return result


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Safely divide two numbers, returning default if division by zero.
    
    Args:
        numerator: Numerator
        denominator: Denominator
        default: Default value for division by zero
        
    Returns:
        float: Result of division or default
        
    Example:
        >>> safe_divide(10, 2)
        5.0
        >>> safe_divide(10, 0)
        0.0
    """
    try:
        return numerator / denominator
    except ZeroDivisionError:
        return default


def is_running_in_docker() -> bool:
    """
    Check if running inside Docker container.
    
    Returns:
        bool: True if running in Docker
    """
    try:
        with open('/proc/1/cgroup', 'r') as f:
            return 'docker' in f.read()
    except FileNotFoundError:
        return False


def get_memory_usage() -> Dict[str, float]:
    """
    Get current memory usage information.
    
    Returns:
        Dict[str, float]: Memory usage info in MB
    """
    try:
        import psutil
        process = psutil.Process()
        memory_info = process.memory_info()
        
        return {
            "rss_mb": memory_info.rss / 1024 / 1024,  # Resident Set Size
            "vms_mb": memory_info.vms / 1024 / 1024,  # Virtual Memory Size
            "percent": process.memory_percent(),
        }
    except ImportError:
        logger.warning("psutil not available for memory monitoring")
        return {"rss_mb": 0.0, "vms_mb": 0.0, "percent": 0.0}


def get_system_info() -> Dict[str, Any]:
    """
    Get system information.
    
    Returns:
        Dict[str, Any]: System information
    """
    import platform
    
    return {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
        "hostname": platform.node(),
        "in_docker": is_running_in_docker(),
    }


def progress_bar(
    current: int, 
    total: int, 
    length: int = 50, 
    prefix: str = 'Progress'
) -> str:
    """
    Generate a progress bar string.
    
    Args:
        current: Current progress value
        total: Total value
        length: Length of progress bar
        prefix: Prefix text
        
    Returns:
        str: Progress bar string
        
    Example:
        >>> progress_bar(75, 100)
        'Progress |███████████████████████████████████████▏      | 75.0%'
    """
    percent = 100.0 * current / total
    filled_length = int(length * current // total)
    bar = '█' * filled_length + '▏' * (length - filled_length)
    
    return f'\r{prefix} |{bar}| {percent:.1f}%'


# Import math for format_file_size function
import math