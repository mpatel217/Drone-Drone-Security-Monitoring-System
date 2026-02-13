"""
Custom exceptions for Drone Security Agent.

This module defines all custom exceptions used throughout the application
with proper error messages, context information, and inheritance hierarchy.
"""

from typing import Dict, Any, Optional


class DroneAgentException(Exception):
    """
    Base exception class for all Drone Security Agent errors.
    
    This is the base class for all custom exceptions in the application.
    It provides common functionality for error handling, logging, and
    context information.
    
    Attributes:
        message: Human-readable error message
        error_code: Unique error code for programmatic handling
        context: Additional context information about the error
        
    Example:
        >>> raise DroneAgentException("Something went wrong", error_code="DA001")
    """
    
    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code or "DA000"
        self.context = context or {}
        super().__init__(self.message)
    
    def __str__(self) -> str:
        """Return formatted error message."""
        error_str = f"[{self.error_code}] {self.message}"
        if self.context:
            error_str += f" | Context: {self.context}"
        return error_str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for serialization."""
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "error_code": self.error_code,
            "context": self.context,
        }


class ConfigurationError(DroneAgentException):
    """
    Exception raised for configuration-related errors.
    
    This exception is raised when there are issues with configuration
    loading, validation, or environment setup.
    
    Example:
        >>> raise ConfigurationError("Invalid database path", error_code="CFG001")
    """
    
    def __init__(
        self,
        message: str,
        config_field: Optional[str] = None,
        config_value: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if config_field:
            context["config_field"] = config_field
        if config_value:
            context["config_value"] = config_value
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "CFG001"),
            context=context
        )


class DatabaseError(DroneAgentException):
    """
    Exception raised for database-related errors.
    
    This exception is raised when there are issues with database
    connections, queries, transactions, or data integrity.
    
    Example:
        >>> raise DatabaseError("Failed to connect to database", error_code="DB001")
    """
    
    def __init__(
        self,
        message: str,
        operation: Optional[str] = None,
        table_name: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if operation:
            context["operation"] = operation
        if table_name:
            context["table_name"] = table_name
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "DB001"),
            context=context
        )


class ModelLoadError(DroneAgentException):
    """
    Exception raised when AI models fail to load.
    
    This exception is raised when there are issues loading,
    initializing, or using AI models like YOLO or VLM.
    
    Example:
        >>> raise ModelLoadError("Failed to load YOLO model", model_name="yolov10n")
    """
    
    def __init__(
        self,
        message: str,
        model_name: Optional[str] = None,
        model_path: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if model_name:
            context["model_name"] = model_name
        if model_path:
            context["model_path"] = model_path
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "MDL001"),
            context=context
        )


class ProcessingError(DroneAgentException):
    """
    Exception raised during frame or data processing.
    
    This exception is raised when there are issues processing
    frames, telemetry data, or other data processing operations.
    
    Example:
        >>> raise ProcessingError("Frame processing failed", frame_id=123)
    """
    
    def __init__(
        self,
        message: str,
        frame_id: Optional[int] = None,
        processing_stage: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if frame_id is not None:
            context["frame_id"] = frame_id
        if processing_stage:
            context["processing_stage"] = processing_stage
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "PROC001"),
            context=context
        )


class ValidationError(DroneAgentException):
    """
    Exception raised for data validation errors.
    
    This exception is raised when input data fails validation
    checks or doesn't meet required format specifications.
    
    Example:
        >>> raise ValidationError("Invalid GPS coordinates", field="latitude")
    """
    
    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        value: Optional[Any] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if field:
            context["field"] = field
        if value is not None:
            context["value"] = str(value)
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "VAL001"),
            context=context
        )


class AlertError(DroneAgentException):
    """
    Exception raised for alert generation errors.
    
    This exception is raised when there are issues with
    alert generation, processing, or delivery.
    
    Example:
        >>> raise AlertError("Failed to generate alert", alert_type="intrusion")
    """
    
    def __init__(
        self,
        message: str,
        alert_type: Optional[str] = None,
        alert_id: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if alert_type:
            context["alert_type"] = alert_type
        if alert_id:
            context["alert_id"] = alert_id
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "ALT001"),
            context=context
        )


class SearchError(DroneAgentException):
    """
    Exception raised for search and indexing errors.
    
    This exception is raised when there are issues with
    frame indexing, vector search, or query processing.
    
    Example:
        >>> raise SearchError("FAISS index not found", index_path="/path/to/index")
    """
    
    def __init__(
        self,
        message: str,
        query: Optional[str] = None,
        index_name: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if query:
            context["query"] = query
        if index_name:
            context["index_name"] = index_name
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "SRC001"),
            context=context
        )


class AgentError(DroneAgentException):
    """
    Exception raised for LangChain agent errors.
    
    This exception is raised when there are issues with
    LangChain agents, tools, or decision-making processes.
    
    Example:
        >>> raise AgentError("Agent reasoning failed", agent_name="security_agent")
    """
    
    def __init__(
        self,
        message: str,
        agent_name: Optional[str] = None,
        tool_name: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if agent_name:
            context["agent_name"] = agent_name
        if tool_name:
            context["tool_name"] = tool_name
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "AGT001"),
            context=context
        )


class PerformanceError(DroneAgentException):
    """
    Exception raised for performance-related issues.
    
    This exception is raised when operations exceed time limits,
    memory constraints, or other performance thresholds.
    
    Example:
        >>> raise PerformanceError("Processing timeout exceeded", timeout=30.0)
    """
    
    def __init__(
        self,
        message: str,
        operation: Optional[str] = None,
        timeout: Optional[float] = None,
        memory_usage: Optional[int] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if operation:
            context["operation"] = operation
        if timeout is not None:
            context["timeout"] = timeout
        if memory_usage is not None:
            context["memory_usage"] = memory_usage
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "PERF001"),
            context=context
        )


class SecurityError(DroneAgentException):
    """
    Exception raised for security-related issues.
    
    This exception is raised when there are security violations,
    authentication failures, or authorization issues.
    
    Example:
        >>> raise SecurityError("Unauthorized access attempt", user_id="user123")
    """
    
    def __init__(
        self,
        message: str,
        user_id: Optional[str] = None,
        resource: Optional[str] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if user_id:
            context["user_id"] = user_id
        if resource:
            context["resource"] = resource
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "SEC001"),
            context=context
        )


class IntegrationError(DroneAgentException):
    """
    Exception raised for integration and API errors.
    
    This exception is raised when there are issues with
    external service integration, API calls, or network operations.
    
    Example:
        >>> raise IntegrationError("API request failed", service="huggingface")
    """
    
    def __init__(
        self,
        message: str,
        service: Optional[str] = None,
        status_code: Optional[int] = None,
        **kwargs
    ):
        context = kwargs.get("context", {})
        if service:
            context["service"] = service
        if status_code is not None:
            context["status_code"] = status_code
        
        super().__init__(
            message,
            error_code=kwargs.get("error_code", "INT001"),
            context=context
        )


# Exception mapping for error code lookup
EXCEPTION_MAP = {
    "CFG": ConfigurationError,
    "DB": DatabaseError,
    "MDL": ModelLoadError,
    "PROC": ProcessingError,
    "VAL": ValidationError,
    "ALT": AlertError,
    "SRC": SearchError,
    "AGT": AgentError,
    "PERF": PerformanceError,
    "SEC": SecurityError,
    "INT": IntegrationError,
}


def get_exception_class(error_code: str) -> type:
    """
    Get exception class based on error code prefix.
    
    Args:
        error_code: Error code (e.g., "CFG001", "DB002")
        
    Returns:
        type: Exception class corresponding to error code
        
    Example:
        >>> exc_class = get_exception_class("CFG001")
        >>> isinstance(exc_class(), ConfigurationError)
        True
    """
    prefix = error_code.split("0")[0] if "0" in error_code else error_code[:3]
    return EXCEPTION_MAP.get(prefix, DroneAgentException)