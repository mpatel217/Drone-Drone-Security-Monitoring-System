"""
Pydantic settings for Drone Security Agent configuration management.

This module provides a comprehensive configuration system using Pydantic
BaseSettings for environment variable loading, validation, and type safety.
"""

import os
import re
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from functools import lru_cache
try:
    from pydantic_settings import BaseSettings
    from pydantic import Field, validator, root_validator
except ImportError:
    from pydantic import BaseSettings, Field, validator, root_validator
from pydantic.types import PositiveInt, PositiveFloat
import logging

from .constants import (
    PROJECT_ROOT,
    SUPPORTED_YOLO_MODELS,
    SUPPORTED_VLM_MODELS,
    SUPPORTED_EMBEDDING_MODELS,
    ENVIRONMENT_DEFAULTS,
    VALIDATION_PATTERNS,
    LOG_LEVELS,
    ALERT_TYPES,
    SECURITY_ZONES,
    MIN_GPS_LATITUDE,
    MAX_GPS_LATITUDE,
    MIN_GPS_LONGITUDE,
    MAX_GPS_LONGITUDE,
)

logger = logging.getLogger(__name__)


class DroneSettings(BaseSettings):
    """
    Comprehensive configuration settings for Drone Security Agent.
    
    This class manages all configuration parameters including environment
    variables, model settings, database configuration, and processing
    parameters with validation and type safety.
    
    Attributes:
        app_name: Application name for logging and identification
        debug: Enable debug mode with verbose logging
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        environment: Environment name (development, production, testing)
        
    Example:
        >>> settings = DroneSettings()
        >>> print(settings.app_name)
        'Drone Security Agent'
        >>> settings.ensure_directories()
    """
    
    # Application Settings
    app_name: str = Field(
        default="Drone Security Agent",
        env="APP_NAME",
        description="Application name for identification"
    )
    
    debug: bool = Field(
        default=ENVIRONMENT_DEFAULTS["DEBUG"],
        env="DEBUG",
        description="Enable debug mode with verbose logging"
    )
    
    log_level: str = Field(
        default=ENVIRONMENT_DEFAULTS["LOG_LEVEL"],
        env="LOG_LEVEL",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)"
    )
    
    environment: str = Field(
        default="development",
        env="ENVIRONMENT",
        description="Environment name (development, production, testing)"
    )
    
    # Database Settings
    sqlite_db_path: Path = Field(
        default=Path("data/databases/drone.db"),
        env="SQLITE_DB_PATH",
        description="Path to SQLite database file"
    )
    
    faiss_index_path: Path = Field(
        default=Path("data/databases/frame_index.faiss"),
        env="FAISS_INDEX_PATH",
        description="Path to FAISS vector index file"
    )
    
    database_timeout: PositiveInt = Field(
        default=30,
        env="DATABASE_TIMEOUT",
        description="Database connection timeout in seconds"
    )
    
    database_max_connections: PositiveInt = Field(
        default=10,
        env="DATABASE_MAX_CONNECTIONS",
        description="Maximum number of database connections"
    )
    
    # AI Model Settings
    yolo_model_path: Path = Field(
        default=Path("data/models/yolov10n.pt"),
        env="YOLO_MODEL_PATH",
        description="Path to YOLO model file"
    )
    
    vlm_model_name: str = Field(
        default=SUPPORTED_VLM_MODELS[0],
        env="VLM_MODEL_NAME",
        description="Vision Language Model name from Hugging Face"
    )
    
    embedding_model_name: str = Field(
        default=SUPPORTED_EMBEDDING_MODELS[1],
        env="EMBEDDING_MODEL_NAME",
        description="Embedding model name for semantic search"
    )
    
    use_gpu: bool = Field(
        default=ENVIRONMENT_DEFAULTS["USE_GPU"],
        env="USE_GPU",
        description="Use GPU acceleration for AI models"
    )
    
    model_cache_dir: Path = Field(
        default=Path("data/models"),
        env="MODEL_CACHE_DIR",
        description="Directory for caching downloaded models"
    )
    
    # Processing Settings
    max_frames_per_batch: PositiveInt = Field(
        default=ENVIRONMENT_DEFAULTS["MAX_FRAMES_PER_BATCH"],
        env="MAX_FRAMES_PER_BATCH",
        description="Maximum number of frames to process in a batch"
    )
    
    processing_timeout: PositiveInt = Field(
        default=ENVIRONMENT_DEFAULTS["PROCESSING_TIMEOUT"],
        env="PROCESSING_TIMEOUT",
        description="Processing timeout in seconds"
    )
    
    alert_threshold: float = Field(
        default=ENVIRONMENT_DEFAULTS["ALERT_THRESHOLD"],
        ge=0.0,
        le=1.0,
        env="ALERT_THRESHOLD",
        description="Alert generation threshold (0.0-1.0)"
    )
    
    min_confidence_threshold: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        env="MIN_CONFIDENCE_THRESHOLD",
        description="Minimum confidence threshold for detections"
    )
    
    max_memory_usage_mb: PositiveInt = Field(
        default=4000,
        env="MAX_MEMORY_USAGE_MB",
        description="Maximum memory usage in megabytes"
    )
    
    # Simulation Settings
    simulation_mode: bool = Field(
        default=ENVIRONMENT_DEFAULTS["SIMULATION_MODE"],
        env="SIMULATION_MODE",
        description="Enable simulation mode with mock data"
    )
    
    frame_count: PositiveInt = Field(
        default=ENVIRONMENT_DEFAULTS["FRAME_COUNT"],
        env="FRAME_COUNT",
        description="Number of frames to generate in simulation mode"
    )
    
    simulation_speed: PositiveFloat = Field(
        default=ENVIRONMENT_DEFAULTS["SIMULATION_SPEED"],
        env="SIMULATION_SPEED",
        description="Simulation speed multiplier"
    )
    
    mock_ai_models: bool = Field(
        default=True,
        env="MOCK_AI_MODELS",
        description="Use mock AI models for testing"
    )
    
    # Alert Configuration
    enable_alerts: bool = Field(
        default=True,
        env="ENABLE_ALERTS",
        description="Enable alert generation system"
    )
    
    alert_cooldown_minutes: PositiveInt = Field(
        default=5,
        env="ALERT_COOLDOWN_MINUTES",
        description="Cooldown period between similar alerts in minutes"
    )
    
    max_alerts_per_hour: PositiveInt = Field(
        default=50,
        env="MAX_ALERTS_PER_HOUR",
        description="Maximum number of alerts per hour"
    )
    
    email_notifications: bool = Field(
        default=False,
        env="EMAIL_NOTIFICATIONS",
        description="Enable email notifications for alerts"
    )
    
    # Security Settings
    secret_key: str = Field(
        default="your-secret-key-change-in-production",
        env="SECRET_KEY",
        description="Secret key for encryption and signing"
    )
    
    allowed_hosts: List[str] = Field(
        default=["localhost", "127.0.0.1"],
        env="ALLOWED_HOSTS",
        description="Allowed hosts for API access"
    )
    
    # API Settings (for future features)
    api_host: str = Field(
        default="0.0.0.0",
        env="API_HOST",
        description="API server host address"
    )
    
    api_port: PositiveInt = Field(
        default=8000,
        env="API_PORT",
        description="API server port"
    )
    
    api_workers: PositiveInt = Field(
        default=1,
        env="API_WORKERS",
        description="Number of API worker processes"
    )
    
    # External API Keys (optional)
    openai_api_key: Optional[str] = Field(
        default=None,
        env="OPENAI_API_KEY",
        description="OpenAI API key for GPT models"
    )
    
    huggingface_token: Optional[str] = Field(
        default=None,
        env="HUGGINGFACE_TOKEN",
        description="Hugging Face token for private models"
    )
    
    # Performance Monitoring
    enable_performance_monitoring: bool = Field(
        default=True,
        env="ENABLE_PERFORMANCE_MONITORING",
        description="Enable performance monitoring and metrics"
    )
    
    metrics_collection_interval: PositiveInt = Field(
        default=30,
        env="METRICS_COLLECTION_INTERVAL",
        description="Metrics collection interval in seconds"
    )
    
    # Data Retention
    frame_retention_days: PositiveInt = Field(
        default=30,
        env="FRAME_RETENTION_DAYS",
        description="Number of days to retain frame data"
    )
    
    log_retention_days: PositiveInt = Field(
        default=7,
        env="LOG_RETENTION_DAYS",
        description="Number of days to retain log files"
    )
    
    alert_retention_days: PositiveInt = Field(
        default=90,
        env="ALERT_RETENTION_DAYS",
        description="Number of days to retain alert data"
    )
    
    class Config:
        """Pydantic configuration."""
        
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        arbitrary_types_allowed = True
        validate_assignment = True
        extra = "ignore"  # Ignore extra environment variables
        
        schema_extra = {
            "example": {
                "app_name": "Drone Security Agent",
                "debug": False,
                "log_level": "INFO",
                "simulation_mode": True,
                "frame_count": 20,
                "use_gpu": False,
                "alert_threshold": 0.7,
            }
        }
    
    @validator("log_level")
    def validate_log_level(cls, v):
        """Validate log level is supported."""
        if v not in LOG_LEVELS:
            raise ValueError(f"Log level must be one of {LOG_LEVELS}")
        return v
    
    @validator("vlm_model_name")
    def validate_vlm_model(cls, v):
        """Validate VLM model name is supported."""
        if v not in SUPPORTED_VLM_MODELS:
            logger.warning(f"VLM model {v} not in supported list: {SUPPORTED_VLM_MODELS}")
        return v
    
    @validator("embedding_model_name")
    def validate_embedding_model(cls, v):
        """Validate embedding model name is supported."""
        if v not in SUPPORTED_EMBEDDING_MODELS:
            logger.warning(f"Embedding model {v} not in supported list: {SUPPORTED_EMBEDDING_MODELS}")
        return v
    
    @validator("environment")
    def validate_environment(cls, v):
        """Validate environment name."""
        valid_envs = ["development", "production", "testing", "staging"]
        if v not in valid_envs:
            logger.warning(f"Environment {v} not in recommended list: {valid_envs}")
        return v
    
    @validator("secret_key")
    def validate_secret_key(cls, v, values):
        """Validate secret key is secure in production."""
        if values.get("environment") == "production" and v == "your-secret-key-change-in-production":
            raise ValueError("Secret key must be changed in production environment")
        if len(v) < 32:
            logger.warning("Secret key should be at least 32 characters long")
        return v
    
    @validator("allowed_hosts")
    def validate_allowed_hosts(cls, v):
        """Validate allowed hosts format."""
        for host in v:
            if not re.match(VALIDATION_PATTERNS["ip_address"], host) and host != "localhost":
                if not re.match(r"^[a-zA-Z0-9.-]+$", host):
                    raise ValueError(f"Invalid host format: {host}")
        return v
    
    @root_validator
    def validate_paths_exist(cls, values):
        """Validate that parent directories exist for file paths."""
        path_fields = [
            "sqlite_db_path",
            "faiss_index_path", 
            "yolo_model_path",
            "model_cache_dir"
        ]
        
        for field in path_fields:
            if field in values:
                path = values[field]
                if isinstance(path, (str, Path)):
                    path = Path(path)
                    # Create parent directory if it doesn't exist
                    path.parent.mkdir(parents=True, exist_ok=True)
        
        return values
    
    @root_validator
    def validate_gpu_settings(cls, values):
        """Validate GPU-related settings."""
        use_gpu = values.get("use_gpu", False)
        simulation_mode = values.get("simulation_mode", True)
        
        if use_gpu and simulation_mode:
            logger.warning("GPU acceleration enabled but simulation mode is active")
        
        return values
    
    def ensure_directories(self) -> None:
        """
        Create necessary directories if they don't exist.
        
        This method ensures that all configured directories exist,
        creating them if necessary with appropriate permissions.
        
        Raises:
            PermissionError: If unable to create directories
            OSError: If directory creation fails
        """
        directories = [
            self.sqlite_db_path.parent,
            self.faiss_index_path.parent,
            self.yolo_model_path.parent,
            self.model_cache_dir,
            PROJECT_ROOT / "logs",
            PROJECT_ROOT / "data" / "raw",
            PROJECT_ROOT / "data" / "processed",
            PROJECT_ROOT / "reports",
        ]
        
        for directory in directories:
            try:
                directory.mkdir(parents=True, exist_ok=True)
                logger.debug(f"Ensured directory exists: {directory}")
            except (PermissionError, OSError) as e:
                logger.error(f"Failed to create directory {directory}: {e}")
                raise
    
    def get_database_url(self) -> str:
        """
        Get SQLite database URL for SQLAlchemy.
        
        Returns:
            str: SQLite database URL
            
        Example:
            >>> settings = DroneSettings()
            >>> url = settings.get_database_url()
            >>> print(url)
            'sqlite:///data/databases/drone.db'
        """
        return f"sqlite:///{self.sqlite_db_path}"
    
    def is_production(self) -> bool:
        """
        Check if running in production environment.
        
        Returns:
            bool: True if production environment
        """
        return self.environment.lower() == "production"
    
    def is_development(self) -> bool:
        """
        Check if running in development environment.
        
        Returns:
            bool: True if development environment
        """
        return self.environment.lower() == "development"
    
    def get_log_config(self) -> Dict[str, Any]:
        """
        Get logging configuration dictionary.
        
        Returns:
            Dict[str, Any]: Logging configuration
        """
        return {
            "level": self.log_level,
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": self.log_level,
                    "stream": "ext://sys.stdout",
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "level": "INFO",
                    "filename": "logs/drone_agent.log",
                    "maxBytes": 10485760,  # 10MB
                    "backupCount": 5,
                },
            },
            "root": {
                "level": self.log_level,
                "handlers": ["console", "file"],
            },
        }
    
    def validate_configuration(self) -> List[str]:
        """
        Validate current configuration and return any warnings.
        
        Returns:
            List[str]: List of configuration warnings
        """
        warnings = []
        
        # Check production settings
        if self.is_production():
            if self.debug:
                warnings.append("Debug mode is enabled in production")
            if self.secret_key == "your-secret-key-change-in-production":
                warnings.append("Default secret key is being used in production")
        
        # Check resource limits
        if self.max_memory_usage_mb > 8000:
            warnings.append("Memory usage limit is very high (>8GB)")
        
        # Check simulation settings
        if not self.simulation_mode and self.mock_ai_models:
            warnings.append("Mock AI models enabled but simulation mode is off")
        
        # Check alert settings
        if self.alert_threshold > 0.9:
            warnings.append("Alert threshold is very high, may miss important alerts")
        elif self.alert_threshold < 0.3:
            warnings.append("Alert threshold is very low, may generate false positives")
        
        return warnings
    
    def __repr__(self) -> str:
        """String representation for debugging."""
        return f"DroneSettings(environment={self.environment}, simulation_mode={self.simulation_mode})"


@lru_cache()
def get_settings() -> DroneSettings:
    """
    Get cached settings instance.
    
    This function provides a singleton-like behavior for settings,
    ensuring that configuration is loaded once and cached for
    subsequent access.
    
    Returns:
        DroneSettings: Cached settings instance
        
    Example:
        >>> settings = get_settings()
        >>> print(settings.app_name)
        'Drone Security Agent'
    """
    try:
        settings = DroneSettings()
        settings.ensure_directories()
        
        # Log configuration warnings
        warnings = settings.validate_configuration()
        for warning in warnings:
            logger.warning(f"Configuration warning: {warning}")
        
        logger.info(f"Configuration loaded successfully for {settings.environment} environment")
        return settings
        
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        raise


# Global settings instance (use get_settings() in most cases)
settings = get_settings()