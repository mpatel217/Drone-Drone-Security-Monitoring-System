"""
Application constants for Drone Security Agent.

This module contains all application-wide constants including model names,
file paths, performance thresholds, and other configuration values that
should remain constant across environments.
"""

from pathlib import Path
from typing import Dict, List

# Application Information
APP_NAME = "Drone Security Agent"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "AI-powered drone security monitoring and analysis system"

# Project Structure
PROJECT_ROOT = Path(__file__).parent.parent.parent
SRC_DIR = PROJECT_ROOT / "src"
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
TESTS_DIR = PROJECT_ROOT / "tests"
DOCS_DIR = PROJECT_ROOT / "docs"

# Database Configuration
DEFAULT_DB_NAME = "drone.db"
DEFAULT_FAISS_INDEX = "frame_index.faiss"
DB_CONNECTION_TIMEOUT = 30  # seconds
DB_MAX_CONNECTIONS = 10
DB_RETRY_ATTEMPTS = 3

# AI Model Configuration
SUPPORTED_YOLO_MODELS = [
    "yolov10n.pt",  # Nano - fastest, lowest accuracy
    "yolov10s.pt",  # Small - balanced
    "yolov10m.pt",  # Medium - higher accuracy
    "yolov10l.pt",  # Large - highest accuracy, slowest
]

SUPPORTED_VLM_MODELS = [
    "Qwen/Qwen2.5-VL-7B-Instruct",  # Primary model
    "Salesforce/blip2-opt-2.7b",    # Fallback model
    "microsoft/DialoGPT-medium",     # Lightweight fallback
]

SUPPORTED_EMBEDDING_MODELS = [
    "openai/clip-vit-large-patch14",   # High quality
    "openai/clip-vit-base-patch32",    # Balanced
    "sentence-transformers/all-MiniLM-L6-v2",  # Fast
]

# Performance Thresholds
FRAME_PROCESSING_TIMEOUT = 2.0  # seconds per frame
ALERT_GENERATION_TIMEOUT = 5.0  # seconds from detection to alert
SEARCH_QUERY_TIMEOUT = 0.1      # seconds for semantic search
MAX_MEMORY_USAGE_MB = 4000       # Maximum memory usage in MB
MAX_BATCH_SIZE = 50             # Maximum frames per batch
MIN_CONFIDENCE_THRESHOLD = 0.3   # Minimum detection confidence

# Alert Configuration
ALERT_TYPES = [
    "intrusion",        # Unauthorized person/vehicle
    "vehicle",          # Vehicle in restricted area/time
    "anomaly",          # Unusual behavior or object
    "system_error",     # Technical system issues
    "maintenance",      # Scheduled maintenance alerts
]

ALERT_SEVERITY_LEVELS = {
    1: "LOW",       # Informational
    2: "MEDIUM",    # Attention required
    3: "HIGH",      # Action recommended
    4: "CRITICAL",  # Immediate action required
    5: "EMERGENCY", # Emergency response needed
}

ALERT_COOLDOWN_MINUTES = 5      # Minimum time between similar alerts
MAX_ALERTS_PER_HOUR = 50        # Rate limiting

# Security Zones
SECURITY_ZONES = [
    "public",           # Public accessible areas
    "restricted",       # Restricted access areas
    "prohibited",       # No access areas
    "gate",            # Entry/exit points
    "parking",         # Parking areas
    "building",        # Building perimeter
    "fence",           # Fence line
    "loading_dock",    # Loading/unloading areas
]

# Time-based Security Rules
SECURITY_TIME_RULES = {
    "business_hours": {"start": "08:00", "end": "18:00"},
    "extended_hours": {"start": "06:00", "end": "22:00"},
    "night_shift": {"start": "22:00", "end": "06:00"},
    "weekend_hours": {"start": "09:00", "end": "17:00"},
}

# Object Detection Classes (VisDrone format)
VISDRONE_CLASSES = [
    "ignored_regions",    # 0
    "pedestrian",        # 1
    "people",            # 2
    "bicycle",           # 3
    "car",               # 4
    "van",               # 5
    "truck",             # 6
    "tricycle",          # 7
    "awning-tricycle",   # 8
    "bus",               # 9
    "motor",             # 10
]

# Simulation Configuration
SIMULATION_SCENARIOS = [
    "normal_patrol",      # Regular patrol patterns
    "suspicious_activity", # Unusual behavior
    "vehicle_intrusion",  # Unauthorized vehicles
    "person_intrusion",   # Unauthorized persons
    "equipment_failure",  # System malfunctions
    "weather_conditions", # Various weather scenarios
    "night_operations",   # Low-light conditions
    "multiple_objects",   # Complex scenes
]

# File Extensions
SUPPORTED_VIDEO_FORMATS = [".mp4", ".avi", ".mov", ".mkv", ".webm"]
SUPPORTED_IMAGE_FORMATS = [".jpg", ".jpeg", ".png", ".bmp", ".tiff"]
SUPPORTED_DATA_FORMATS = [".json", ".csv", ".parquet", ".pickle"]

# Logging Configuration
LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LOG_ROTATION_SIZE = "10 MB"
LOG_RETENTION_DAYS = 7
LOG_COMPRESSION = "zip"

# API Configuration (for future web interface)
DEFAULT_API_HOST = "0.0.0.0"
DEFAULT_API_PORT = 8000
API_RATE_LIMIT = 100  # requests per minute
API_TIMEOUT = 30      # seconds

# Vector Search Configuration
FAISS_INDEX_TYPES = [
    "Flat",           # Exact search, no compression
    "IVFFlat",        # Inverted file, faster search
    "HNSW",           # Hierarchical navigable small world
    "PQ",             # Product quantization, memory efficient
]

DEFAULT_SEARCH_K = 5          # Default number of search results
MAX_SEARCH_RESULTS = 100      # Maximum search results
EMBEDDING_DIMENSION = 768     # CLIP embedding dimension

# Error Handling
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 1
EXPONENTIAL_BACKOFF_FACTOR = 2
CIRCUIT_BREAKER_THRESHOLD = 5  # failures before opening circuit
CIRCUIT_BREAKER_TIMEOUT = 60   # seconds before trying again

# Monitoring and Health Checks
HEALTH_CHECK_INTERVAL = 60     # seconds
METRICS_COLLECTION_INTERVAL = 30  # seconds
COMPONENT_TIMEOUT = 10         # seconds for health checks

# Data Validation
MIN_FRAME_DESCRIPTION_LENGTH = 5
MAX_FRAME_DESCRIPTION_LENGTH = 1000
MIN_GPS_LATITUDE = -90.0
MAX_GPS_LATITUDE = 90.0
MIN_GPS_LONGITUDE = -180.0
MAX_GPS_LONGITUDE = 180.0
MIN_ALTITUDE_METERS = 0
MAX_ALTITUDE_METERS = 400      # FAA limit for drones

# Export Formats
EXPORT_FORMATS = {
    "json": {"extension": ".json", "mime_type": "application/json"},
    "csv": {"extension": ".csv", "mime_type": "text/csv"},
    "excel": {"extension": ".xlsx", "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    "pdf": {"extension": ".pdf", "mime_type": "application/pdf"},
    "html": {"extension": ".html", "mime_type": "text/html"},
}

# Environment Defaults (fallback values)
ENVIRONMENT_DEFAULTS = {
    "DEBUG": False,
    "LOG_LEVEL": "INFO",
    "SIMULATION_MODE": True,
    "USE_GPU": False,
    "FRAME_COUNT": 20,
    "SIMULATION_SPEED": 1.0,
    "ALERT_THRESHOLD": 0.7,
    "MAX_FRAMES_PER_BATCH": 10,
    "PROCESSING_TIMEOUT": 30,
}

# Feature Flags
FEATURE_FLAGS = {
    "ENABLE_REAL_TIME_PROCESSING": True,
    "ENABLE_BATCH_PROCESSING": True,
    "ENABLE_ALERT_GENERATION": True,
    "ENABLE_FRAME_INDEXING": True,
    "ENABLE_PERFORMANCE_MONITORING": True,
    "ENABLE_API_SERVER": False,  # Disabled for initial version
    "ENABLE_WEB_DASHBOARD": False,  # Future feature
    "ENABLE_MOBILE_NOTIFICATIONS": False,  # Future feature
}

# Regular Expressions for Validation
VALIDATION_PATTERNS = {
    "email": r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
    "phone": r"^\+?1?\d{9,15}$",
    "ip_address": r"^(\d{1,3}\.){3}\d{1,3}$",
    "url": r"^https?://(?:[-\w.])+(?:\:[0-9]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:\#(?:[\w.])*)?)?$",
    "version": r"^\d+\.\d+\.\d+(?:-[a-zA-Z0-9]+)?$",
}