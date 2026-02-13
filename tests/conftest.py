"""
Pytest configuration and shared fixtures for Drone Security Agent tests.

This module provides common test fixtures, configuration, and utilities
used across all test suites.
"""

import os
import sys
import pytest
import tempfile
import shutil
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Generator

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.config.settings import DroneSettings
from src.utils.helpers import get_timestamp


@pytest.fixture(scope="session")
def test_data_dir() -> Path:
    """
    Create a temporary directory for test data.
    
    Returns:
        Path: Temporary directory path
    """
    temp_dir = Path(tempfile.mkdtemp(prefix="drone_test_"))
    yield temp_dir
    # Cleanup after all tests
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def temp_settings(test_data_dir) -> DroneSettings:
    """
    Create temporary settings for testing.
    
    Args:
        test_data_dir: Temporary directory for test files
        
    Returns:
        DroneSettings: Test configuration settings
    """
    settings = DroneSettings(
        # Test-specific paths
        sqlite_db_path=test_data_dir / "test_drone.db",
        faiss_index_path=test_data_dir / "test_index.faiss",
        yolo_model_path=test_data_dir / "models" / "test_yolo.pt",
        model_cache_dir=test_data_dir / "models",
        
        # Test-friendly settings
        debug=True,
        log_level="DEBUG",
        simulation_mode=True,
        mock_ai_models=True,
        frame_count=5,
        max_frames_per_batch=3,
        processing_timeout=10,
        alert_threshold=0.5,
        
        # Test environment
        environment="testing",
        secret_key="test-secret-key-for-testing-only",
    )
    
    # Ensure directories exist
    settings.ensure_directories()
    
    return settings


@pytest.fixture
def mock_frame_data() -> Dict[str, Any]:
    """
    Standard mock frame data for testing.
    
    Returns:
        Dict[str, Any]: Mock frame data dictionary
    """
    return {
        "frame_id": 1,
        "timestamp": "2025-01-01T23:01:00Z",
        "description": "Blue truck at main gate during evening hours",
        "location": {
            "zone": "gate",
            "lat": 37.7749,
            "lon": -122.4194
        },
        "detections": [
            {
                "class": "truck",
                "confidence": 0.95,
                "bbox": [100, 100, 200, 200]
            }
        ],
        "analysis": "Large blue truck detected at main entrance gate. Vehicle appears to be commercial delivery truck.",
        "file_path": "/test/frames/frame_001.jpg",
        "file_size_bytes": 2048576
    }


@pytest.fixture
def mock_telemetry_data() -> Dict[str, Any]:
    """
    Standard mock telemetry data for testing.
    
    Returns:
        Dict[str, Any]: Mock telemetry data dictionary
    """
    return {
        "telemetry_id": 1,
        "frame_id": 1,
        "timestamp": "2025-01-01T23:01:00Z",
        "gps_lat": 37.7749,
        "gps_lon": -122.4194,
        "altitude_meters": 50.0,
        "speed_mps": 2.5,
        "heading_degrees": 180.0,
        "camera_pitch": -45.0,
        "camera_yaw": 0.0,
        "camera_roll": 0.0,
        "battery_percent": 85.0,
        "signal_strength": 90.0,
        "weather_condition": "clear",
        "visibility_level": "high",
        "sensor_data": {
            "gps_accuracy": 3.0,
            "compass_heading": 180.2,
            "accelerometer": {"x": 0.1, "y": 0.2, "z": 9.8}
        }
    }


@pytest.fixture
def mock_alert_data() -> Dict[str, Any]:
    """
    Standard mock alert data for testing.
    
    Returns:
        Dict[str, Any]: Mock alert data dictionary
    """
    return {
        "alert_id": 1,
        "frame_id": 1,
        "timestamp": "2025-01-01T23:01:00Z",
        "alert_type": "vehicle",
        "severity": 3,
        "message": "Unauthorized vehicle detected at main gate after business hours",
        "reasoning": "Large truck detected at 23:01, outside of normal delivery hours (08:00-18:00)",
        "action_taken": "alert_generated",
        "resolved": False,
        "context": {
            "detection_confidence": 0.95,
            "time_violation": True,
            "location_zone": "gate"
        }
    }


@pytest.fixture
def initialized_test_db(temp_settings) -> Path:
    """
    Create and initialize test database with schema.
    
    Args:
        temp_settings: Test settings configuration
        
    Returns:
        Path: Path to initialized test database
    """
    db_path = temp_settings.sqlite_db_path
    
    # Create database schema
    with sqlite3.connect(str(db_path)) as conn:
        cursor = conn.cursor()
        
        # Enable foreign keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Create tables (simplified for testing)
        cursor.execute("""
            CREATE TABLE frames (
                frame_id INTEGER PRIMARY KEY,
                timestamp DATETIME NOT NULL,
                description TEXT,
                location_zone TEXT,
                location_lat REAL,
                location_lon REAL,
                detections JSON,
                analysis JSON,
                alert_triggered BOOLEAN DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE alerts (
                alert_id INTEGER PRIMARY KEY,
                frame_id INTEGER,
                timestamp DATETIME NOT NULL,
                alert_type TEXT NOT NULL,
                severity INTEGER NOT NULL,
                message TEXT NOT NULL,
                reasoning TEXT,
                resolved BOOLEAN DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE telemetry (
                telemetry_id INTEGER PRIMARY KEY,
                frame_id INTEGER,
                timestamp DATETIME NOT NULL,
                gps_lat REAL,
                gps_lon REAL,
                altitude_meters REAL,
                speed_mps REAL,
                heading_degrees REAL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE system_logs (
                log_id INTEGER PRIMARY KEY,
                timestamp DATETIME NOT NULL,
                level TEXT NOT NULL,
                component TEXT NOT NULL,
                message TEXT NOT NULL,
                context JSON,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create indexes
        cursor.execute("CREATE INDEX idx_frames_timestamp ON frames(timestamp)")
        cursor.execute("CREATE INDEX idx_alerts_timestamp ON alerts(timestamp)")
        cursor.execute("CREATE INDEX idx_alerts_severity ON alerts(severity)")
        
        conn.commit()
    
    return db_path


@pytest.fixture
def sample_frame_batch() -> list:
    """
    Generate a batch of sample frames for testing.
    
    Returns:
        list: List of frame data dictionaries
    """
    frames = []
    base_time = datetime(2025, 1, 1, 23, 0, 0)
    
    frame_scenarios = [
        {"desc": "Blue truck at gate", "zone": "gate", "detection": "truck"},
        {"desc": "Person walking near fence", "zone": "fence", "detection": "person"},
        {"desc": "Car in parking lot", "zone": "parking", "detection": "car"},
        {"desc": "Delivery van at loading dock", "zone": "loading_dock", "detection": "van"},
        {"desc": "Security guard patrolling", "zone": "building", "detection": "person"},
    ]
    
    for i, scenario in enumerate(frame_scenarios):
        timestamp = base_time.replace(minute=i).isoformat() + 'Z'
        
        frame = {
            "frame_id": i + 1,
            "timestamp": timestamp,
            "description": scenario["desc"],
            "location": {
                "zone": scenario["zone"],
                "lat": 37.7749 + (i * 0.001),  # Slightly different locations
                "lon": -122.4194 + (i * 0.001)
            },
            "detections": [
                {
                    "class": scenario["detection"],
                    "confidence": 0.8 + (i * 0.03),  # Varying confidence
                    "bbox": [100 + i*10, 100 + i*10, 200 + i*10, 200 + i*10]
                }
            ]
        }
        frames.append(frame)
    
    return frames


@pytest.fixture
def mock_yolo_detections() -> list:
    """
    Mock YOLO detection results for testing.
    
    Returns:
        list: List of detection dictionaries
    """
    return [
        {
            "class": "car",
            "confidence": 0.92,
            "bbox": [150, 200, 300, 400],
            "class_id": 4
        },
        {
            "class": "person", 
            "confidence": 0.87,
            "bbox": [50, 100, 120, 350],
            "class_id": 1
        },
        {
            "class": "truck",
            "confidence": 0.94,
            "bbox": [200, 150, 450, 380],
            "class_id": 6
        }
    ]


@pytest.fixture
def mock_vlm_analysis() -> str:
    """
    Mock VLM analysis result for testing.
    
    Returns:
        str: Mock analysis text
    """
    return (
        "The scene shows a busy parking area with multiple vehicles. "
        "A large blue truck is prominently positioned near the main entrance gate. "
        "The lighting conditions suggest this is during evening or night hours. "
        "Security assessment: Vehicle activity after normal business hours requires attention. "
        "Recommended action: Verify if truck has authorization for after-hours access."
    )


# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests") 
    config.addinivalue_line("markers", "performance: Performance tests")
    config.addinivalue_line("markers", "slow: Tests that take more than 1 second")
    config.addinivalue_line("markers", "database: Tests requiring database")
    config.addinivalue_line("markers", "ai_models: Tests requiring AI models")


def pytest_collection_modifyitems(config, items):
    """Automatically mark tests based on their names and locations."""
    for item in items:
        # Mark database tests
        if "database" in item.nodeid or "db" in item.nodeid:
            item.add_marker(pytest.mark.database)
        
        # Mark AI model tests
        if any(keyword in item.nodeid for keyword in ["yolo", "vlm", "model", "detection"]):
            item.add_marker(pytest.mark.ai_models)
        
        # Mark integration tests
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        
        # Mark unit tests (default for tests in unit/ directory)
        if "unit" in item.nodeid:
            item.add_marker(pytest.mark.unit)


@pytest.fixture(autouse=True)
def setup_test_environment(temp_settings):
    """
    Automatically set up test environment for each test.
    
    This fixture runs automatically for every test and ensures
    a clean, isolated test environment.
    """
    # Set environment variable for testing
    os.environ["TESTING"] = "true"
    os.environ["LOG_LEVEL"] = "DEBUG"
    
    yield
    
    # Cleanup after test
    if "TESTING" in os.environ:
        del os.environ["TESTING"]


class TestDatabaseConnection:
    """Helper class for test database operations."""
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
    
    def execute_query(self, query: str, params: tuple = ()) -> list:
        """Execute a SELECT query and return results."""
        with sqlite3.connect(str(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
    
    def execute_command(self, command: str, params: tuple = ()) -> int:
        """Execute an INSERT/UPDATE/DELETE command and return affected rows."""
        with sqlite3.connect(str(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(command, params)
            conn.commit()
            return cursor.rowcount
    
    def get_table_count(self, table_name: str) -> int:
        """Get the number of rows in a table."""
        result = self.execute_query(f"SELECT COUNT(*) FROM {table_name}")
        return result[0][0] if result else 0


@pytest.fixture
def db_connection(initialized_test_db) -> TestDatabaseConnection:
    """
    Create a test database connection helper.
    
    Args:
        initialized_test_db: Initialized test database path
        
    Returns:
        TestDatabaseConnection: Database connection helper
    """
    return TestDatabaseConnection(initialized_test_db)