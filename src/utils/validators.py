"""
Data validation utilities for Drone Security Agent.

This module provides comprehensive data validation functions for
frame data, telemetry, GPS coordinates, and other data types.
"""

import re
import json
from typing import Dict, Any, List, Optional, Union, Tuple
from datetime import datetime
from pathlib import Path

from ..config.constants import (
    MIN_GPS_LATITUDE, MAX_GPS_LATITUDE,
    MIN_GPS_LONGITUDE, MAX_GPS_LONGITUDE,
    MIN_ALTITUDE_METERS, MAX_ALTITUDE_METERS,
    MIN_FRAME_DESCRIPTION_LENGTH, MAX_FRAME_DESCRIPTION_LENGTH,
    VISDRONE_CLASSES, SECURITY_ZONES, ALERT_TYPES,
    VALIDATION_PATTERNS
)
from .exceptions import ValidationError


def validate_frame_data(frame_data: Dict[str, Any]) -> bool:
    """
    Validate frame data structure and contents.
    
    Args:
        frame_data: Dictionary containing frame information
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If validation fails
        
    Example:
        >>> frame = {"frame_id": 1, "timestamp": "2025-01-01T12:00:00Z", "description": "Test frame"}
        >>> validate_frame_data(frame)
        True
    """
    required_fields = ["frame_id", "timestamp", "description"]
    
    # Check required fields
    for field in required_fields:
        if field not in frame_data:
            raise ValidationError(
                f"Missing required field: {field}",
                field=field,
                error_code="VAL001"
            )
    
    # Validate frame_id
    frame_id = frame_data["frame_id"]
    if not isinstance(frame_id, int) or frame_id < 0:
        raise ValidationError(
            "Frame ID must be a non-negative integer",
            field="frame_id",
            value=frame_id,
            error_code="VAL002"
        )
    
    # Validate timestamp
    timestamp = frame_data["timestamp"]
    if not validate_timestamp(timestamp):
        raise ValidationError(
            "Invalid timestamp format. Expected ISO format (YYYY-MM-DDTHH:MM:SSZ)",
            field="timestamp",
            value=timestamp,
            error_code="VAL003"
        )
    
    # Validate description
    description = frame_data["description"]
    if not isinstance(description, str):
        raise ValidationError(
            "Description must be a string",
            field="description",
            value=type(description).__name__,
            error_code="VAL004"
        )
    
    if len(description) < MIN_FRAME_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"Description too short. Minimum {MIN_FRAME_DESCRIPTION_LENGTH} characters",
            field="description",
            value=len(description),
            error_code="VAL005"
        )
    
    if len(description) > MAX_FRAME_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"Description too long. Maximum {MAX_FRAME_DESCRIPTION_LENGTH} characters",
            field="description",
            value=len(description),
            error_code="VAL006"
        )
    
    # Validate location if present
    if "location" in frame_data:
        validate_location_data(frame_data["location"])
    
    # Validate detections if present
    if "detections" in frame_data:
        validate_detections(frame_data["detections"])
    
    return True


def validate_telemetry_data(telemetry_data: Dict[str, Any]) -> bool:
    """
    Validate drone telemetry data.
    
    Args:
        telemetry_data: Dictionary containing telemetry information
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If validation fails
    """
    required_fields = ["timestamp"]
    
    # Check required fields
    for field in required_fields:
        if field not in telemetry_data:
            raise ValidationError(
                f"Missing required field: {field}",
                field=field,
                error_code="VAL007"
            )
    
    # Validate timestamp
    if not validate_timestamp(telemetry_data["timestamp"]):
        raise ValidationError(
            "Invalid timestamp format",
            field="timestamp",
            value=telemetry_data["timestamp"],
            error_code="VAL008"
        )
    
    # Validate GPS coordinates if present
    if "gps_lat" in telemetry_data or "gps_lon" in telemetry_data:
        lat = telemetry_data.get("gps_lat")
        lon = telemetry_data.get("gps_lon")
        
        if lat is not None and lon is not None:
            validate_gps_coordinates(lat, lon)
    
    # Validate altitude if present
    if "altitude" in telemetry_data:
        altitude = telemetry_data["altitude"]
        if not isinstance(altitude, (int, float)):
            raise ValidationError(
                "Altitude must be a number",
                field="altitude",
                value=type(altitude).__name__,
                error_code="VAL009"
            )
        
        if altitude < MIN_ALTITUDE_METERS or altitude > MAX_ALTITUDE_METERS:
            raise ValidationError(
                f"Altitude must be between {MIN_ALTITUDE_METERS} and {MAX_ALTITUDE_METERS} meters",
                field="altitude",
                value=altitude,
                error_code="VAL010"
            )
    
    # Validate speed if present
    if "speed" in telemetry_data:
        speed = telemetry_data["speed"]
        if not isinstance(speed, (int, float)) or speed < 0:
            raise ValidationError(
                "Speed must be a non-negative number",
                field="speed",
                value=speed,
                error_code="VAL011"
            )
    
    # Validate heading if present
    if "heading" in telemetry_data:
        heading = telemetry_data["heading"]
        if not isinstance(heading, (int, float)) or not (0 <= heading <= 360):
            raise ValidationError(
                "Heading must be between 0 and 360 degrees",
                field="heading",
                value=heading,
                error_code="VAL012"
            )
    
    return True


def validate_gps_coordinates(latitude: float, longitude: float) -> bool:
    """
    Validate GPS coordinates.
    
    Args:
        latitude: Latitude in decimal degrees
        longitude: Longitude in decimal degrees
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If coordinates are invalid
    """
    if not isinstance(latitude, (int, float)):
        raise ValidationError(
            "Latitude must be a number",
            field="latitude",
            value=type(latitude).__name__,
            error_code="VAL013"
        )
    
    if not isinstance(longitude, (int, float)):
        raise ValidationError(
            "Longitude must be a number",
            field="longitude",
            value=type(longitude).__name__,
            error_code="VAL014"
        )
    
    if not (MIN_GPS_LATITUDE <= latitude <= MAX_GPS_LATITUDE):
        raise ValidationError(
            f"Latitude must be between {MIN_GPS_LATITUDE} and {MAX_GPS_LATITUDE}",
            field="latitude",
            value=latitude,
            error_code="VAL015"
        )
    
    if not (MIN_GPS_LONGITUDE <= longitude <= MAX_GPS_LONGITUDE):
        raise ValidationError(
            f"Longitude must be between {MIN_GPS_LONGITUDE} and {MAX_GPS_LONGITUDE}",
            field="longitude",
            value=longitude,
            error_code="VAL016"
        )
    
    return True


def validate_confidence_score(score: float) -> bool:
    """
    Validate confidence score.
    
    Args:
        score: Confidence score between 0.0 and 1.0
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If score is invalid
    """
    if not isinstance(score, (int, float)):
        raise ValidationError(
            "Confidence score must be a number",
            field="confidence",
            value=type(score).__name__,
            error_code="VAL017"
        )
    
    if not (0.0 <= score <= 1.0):
        raise ValidationError(
            "Confidence score must be between 0.0 and 1.0",
            field="confidence",
            value=score,
            error_code="VAL018"
        )
    
    return True


def validate_timestamp(timestamp: str) -> bool:
    """
    Validate timestamp string in ISO format.
    
    Args:
        timestamp: Timestamp string
        
    Returns:
        bool: True if valid format
    """
    try:
        datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        return True
    except ValueError:
        return False


def validate_location_data(location_data: Dict[str, Any]) -> bool:
    """
    Validate location data structure.
    
    Args:
        location_data: Dictionary containing location information
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If validation fails
    """
    # Validate zone if present
    if "zone" in location_data:
        zone = location_data["zone"]
        if not isinstance(zone, str):
            raise ValidationError(
                "Zone must be a string",
                field="zone",
                value=type(zone).__name__,
                error_code="VAL019"
            )
        
        if zone not in SECURITY_ZONES:
            raise ValidationError(
                f"Invalid security zone. Must be one of: {SECURITY_ZONES}",
                field="zone",
                value=zone,
                error_code="VAL020"
            )
    
    # Validate coordinates if present
    if "lat" in location_data and "lon" in location_data:
        validate_gps_coordinates(location_data["lat"], location_data["lon"])
    
    return True


def validate_detections(detections: List[Dict[str, Any]]) -> bool:
    """
    Validate object detections data.
    
    Args:
        detections: List of detection dictionaries
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If validation fails
    """
    if not isinstance(detections, list):
        raise ValidationError(
            "Detections must be a list",
            field="detections",
            value=type(detections).__name__,
            error_code="VAL021"
        )
    
    for i, detection in enumerate(detections):
        if not isinstance(detection, dict):
            raise ValidationError(
                f"Detection {i} must be a dictionary",
                field=f"detections[{i}]",
                value=type(detection).__name__,
                error_code="VAL022"
            )
        
        # Validate class if present
        if "class" in detection:
            class_name = detection["class"]
            if not isinstance(class_name, str):
                raise ValidationError(
                    f"Detection {i} class must be a string",
                    field=f"detections[{i}].class",
                    value=type(class_name).__name__,
                    error_code="VAL023"
                )
            
            if class_name not in VISDRONE_CLASSES:
                raise ValidationError(
                    f"Invalid detection class: {class_name}. Must be one of: {VISDRONE_CLASSES}",
                    field=f"detections[{i}].class",
                    value=class_name,
                    error_code="VAL024"
                )
        
        # Validate confidence if present
        if "confidence" in detection:
            validate_confidence_score(detection["confidence"])
        
        # Validate bounding box if present
        if "bbox" in detection:
            bbox = detection["bbox"]
            if not isinstance(bbox, list) or len(bbox) != 4:
                raise ValidationError(
                    f"Detection {i} bbox must be a list of 4 numbers [x1, y1, x2, y2]",
                    field=f"detections[{i}].bbox",
                    value=bbox,
                    error_code="VAL025"
                )
            
            for j, coord in enumerate(bbox):
                if not isinstance(coord, (int, float)) or coord < 0:
                    raise ValidationError(
                        f"Detection {i} bbox coordinate {j} must be a non-negative number",
                        field=f"detections[{i}].bbox[{j}]",
                        value=coord,
                        error_code="VAL026"
                    )
    
    return True


def validate_alert_data(alert_data: Dict[str, Any]) -> bool:
    """
    Validate alert data structure.
    
    Args:
        alert_data: Dictionary containing alert information
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If validation fails
    """
    required_fields = ["alert_type", "message", "timestamp"]
    
    # Check required fields
    for field in required_fields:
        if field not in alert_data:
            raise ValidationError(
                f"Missing required field: {field}",
                field=field,
                error_code="VAL027"
            )
    
    # Validate alert type
    alert_type = alert_data["alert_type"]
    if not isinstance(alert_type, str):
        raise ValidationError(
            "Alert type must be a string",
            field="alert_type",
            value=type(alert_type).__name__,
            error_code="VAL028"
        )
    
    if alert_type not in ALERT_TYPES:
        raise ValidationError(
            f"Invalid alert type: {alert_type}. Must be one of: {ALERT_TYPES}",
            field="alert_type",
            value=alert_type,
            error_code="VAL029"
        )
    
    # Validate message
    message = alert_data["message"]
    if not isinstance(message, str) or len(message.strip()) == 0:
        raise ValidationError(
            "Alert message must be a non-empty string",
            field="message",
            value=message,
            error_code="VAL030"
        )
    
    # Validate timestamp
    if not validate_timestamp(alert_data["timestamp"]):
        raise ValidationError(
            "Invalid timestamp format",
            field="timestamp",
            value=alert_data["timestamp"],
            error_code="VAL031"
        )
    
    # Validate severity if present
    if "severity" in alert_data:
        severity = alert_data["severity"]
        if not isinstance(severity, int) or not (1 <= severity <= 5):
            raise ValidationError(
                "Alert severity must be an integer between 1 and 5",
                field="severity",
                value=severity,
                error_code="VAL032"
            )
    
    return True


def validate_email(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email: Email address string
        
    Returns:
        bool: True if valid format
    """
    if not isinstance(email, str):
        return False
    
    return bool(re.match(VALIDATION_PATTERNS["email"], email))


def validate_url(url: str) -> bool:
    """
    Validate URL format.
    
    Args:
        url: URL string
        
    Returns:
        bool: True if valid format
    """
    if not isinstance(url, str):
        return False
    
    return bool(re.match(VALIDATION_PATTERNS["url"], url))


def validate_json_structure(data: str, expected_schema: Dict[str, Any]) -> bool:
    """
    Validate JSON string against expected structure.
    
    Args:
        data: JSON string to validate
        expected_schema: Expected structure with field types
        
    Returns:
        bool: True if valid
        
    Raises:
        ValidationError: If validation fails
    """
    try:
        parsed_data = json.loads(data)
    except json.JSONDecodeError as e:
        raise ValidationError(
            f"Invalid JSON format: {e}",
            field="json_data",
            error_code="VAL033"
        )
    
    for field, expected_type in expected_schema.items():
        if field not in parsed_data:
            raise ValidationError(
                f"Missing required JSON field: {field}",
                field=field,
                error_code="VAL034"
            )
        
        if not isinstance(parsed_data[field], expected_type):
            raise ValidationError(
                f"JSON field {field} must be of type {expected_type.__name__}",
                field=field,
                value=type(parsed_data[field]).__name__,
                error_code="VAL035"
            )
    
    return True


def sanitize_input(input_string: str, max_length: int = 1000) -> str:
    """
    Sanitize input string for safe processing.
    
    Args:
        input_string: Input string to sanitize
        max_length: Maximum allowed length
        
    Returns:
        str: Sanitized string
    """
    if not isinstance(input_string, str):
        input_string = str(input_string)
    
    # Remove potentially dangerous characters
    sanitized = re.sub(r'[<>"\';()&+]', '', input_string)
    
    # Limit length
    sanitized = sanitized[:max_length]
    
    # Strip whitespace
    sanitized = sanitized.strip()
    
    return sanitized