#!/usr/bin/env python3
"""
Database initialization script for Drone Security Agent.

This script creates the SQLite database with all required tables,
indexes, and initial data for the drone security system.
"""

import os
import sys
import sqlite3
import logging
from pathlib import Path
from datetime import datetime

# Add parent directory to path to import from src
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config.settings import get_settings
from src.utils.exceptions import DatabaseError
from src.utils.helpers import ensure_path_exists, get_timestamp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_database_schema(db_path: Path) -> None:
    """
    Create database schema with all required tables.
    
    Args:
        db_path: Path to SQLite database file
        
    Raises:
        DatabaseError: If schema creation fails
    """
    try:
        # Ensure database directory exists
        ensure_path_exists(db_path.parent)
        
        logger.info(f"Creating database schema at: {db_path}")
        
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            
            # Enable foreign key constraints
            cursor.execute("PRAGMA foreign_keys = ON")
            
            # Frames table - stores video frame metadata and analysis results
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS frames (
                    frame_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    description TEXT,
                    location_zone TEXT,
                    location_lat REAL,
                    location_lon REAL,
                    detections JSON,
                    analysis JSON,
                    alert_triggered BOOLEAN DEFAULT FALSE,
                    processing_time_ms REAL,
                    file_path TEXT,
                    file_size_bytes INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Alerts table - stores security alerts and notifications
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    frame_id INTEGER,
                    timestamp DATETIME NOT NULL,
                    alert_type TEXT NOT NULL,
                    severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
                    message TEXT NOT NULL,
                    reasoning TEXT,
                    action_taken TEXT,
                    resolved BOOLEAN DEFAULT FALSE,
                    resolved_at DATETIME,
                    resolved_by TEXT,
                    context JSON,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE SET NULL
                )
            """)
            
            # Telemetry table - stores drone telemetry data
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS telemetry (
                    telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    frame_id INTEGER,
                    timestamp DATETIME NOT NULL,
                    gps_lat REAL,
                    gps_lon REAL,
                    altitude_meters REAL,
                    speed_mps REAL,
                    heading_degrees REAL,
                    camera_pitch REAL,
                    camera_yaw REAL,
                    camera_roll REAL,
                    battery_percent REAL,
                    signal_strength REAL,
                    weather_condition TEXT,
                    visibility_level TEXT,
                    sensor_data JSON,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE
                )
            """)
            
            # System logs table - stores application logs and events
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    level TEXT NOT NULL,
                    component TEXT NOT NULL,
                    message TEXT NOT NULL,
                    context JSON,
                    error_code TEXT,
                    stack_trace TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Performance metrics table - stores performance monitoring data
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS performance_metrics (
                    metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    component TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    duration_ms REAL NOT NULL,
                    memory_usage_mb REAL,
                    cpu_usage_percent REAL,
                    success BOOLEAN NOT NULL,
                    error_message TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Vector embeddings metadata table - stores FAISS index metadata
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS vector_embeddings (
                    embedding_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    frame_id INTEGER NOT NULL,
                    embedding_model TEXT NOT NULL,
                    embedding_dimension INTEGER NOT NULL,
                    faiss_index_id INTEGER,
                    embedding_hash TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE
                )
            """)
            
            # Configuration table - stores dynamic configuration values
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS configuration (
                    config_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    config_key TEXT UNIQUE NOT NULL,
                    config_value TEXT NOT NULL,
                    config_type TEXT NOT NULL DEFAULT 'string',
                    description TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes for performance optimization
            logger.info("Creating database indexes...")
            
            # Indexes on frames table
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON frames(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_location_zone ON frames(location_zone)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_alert_triggered ON frames(alert_triggered)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_created_at ON frames(created_at)")
            
            # Indexes on alerts table
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_type ON alerts(alert_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_resolved ON alerts(resolved)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_frame_id ON alerts(frame_id)")
            
            # Indexes on telemetry table
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_frame_id ON telemetry(frame_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_gps ON telemetry(gps_lat, gps_lon)")
            
            # Indexes on system_logs table
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_system_logs_level ON system_logs(level)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_system_logs_component ON system_logs(component)")
            
            # Indexes on performance_metrics table
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_performance_timestamp ON performance_metrics(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_performance_component ON performance_metrics(component)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_performance_operation ON performance_metrics(operation)")
            
            # Indexes on vector_embeddings table
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_vector_frame_id ON vector_embeddings(frame_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_vector_model ON vector_embeddings(embedding_model)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_vector_hash ON vector_embeddings(embedding_hash)")
            
            # Commit all changes
            conn.commit()
            
            logger.info("Database schema created successfully")
            
    except sqlite3.Error as e:
        error_msg = f"Failed to create database schema: {e}"
        logger.error(error_msg)
        raise DatabaseError(error_msg, operation="create_schema", error_code="DB001")
    except Exception as e:
        error_msg = f"Unexpected error during schema creation: {e}"
        logger.error(error_msg)
        raise DatabaseError(error_msg, operation="create_schema", error_code="DB002")


def insert_initial_data(db_path: Path) -> None:
    """
    Insert initial configuration and reference data.
    
    Args:
        db_path: Path to SQLite database file
    """
    try:
        logger.info("Inserting initial data...")
        
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            
            # Initial configuration values
            initial_config = [
                ('app_version', '1.0.0', 'string', 'Application version'),
                ('db_schema_version', '1.0', 'string', 'Database schema version'),
                ('last_maintenance', get_timestamp(), 'datetime', 'Last maintenance timestamp'),
                ('alert_cooldown_minutes', '5', 'integer', 'Alert cooldown period in minutes'),
                ('max_alerts_per_hour', '50', 'integer', 'Maximum alerts per hour'),
                ('frame_retention_days', '30', 'integer', 'Frame data retention period in days'),
                ('log_retention_days', '7', 'integer', 'Log retention period in days'),
                ('performance_monitoring_enabled', 'true', 'boolean', 'Enable performance monitoring'),
            ]
            
            # Insert configuration data (ignore if already exists)
            for config_key, config_value, config_type, description in initial_config:
                cursor.execute("""
                    INSERT OR IGNORE INTO configuration 
                    (config_key, config_value, config_type, description, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (config_key, config_value, config_type, description, get_timestamp(), get_timestamp()))
            
            # Insert initial system log entry
            cursor.execute("""
                INSERT INTO system_logs 
                (timestamp, level, component, message, context, created_at)
                VALUES (?, 'INFO', 'database', 'Database initialized successfully', '{}', ?)
            """, (get_timestamp(), get_timestamp()))
            
            conn.commit()
            logger.info("Initial data inserted successfully")
            
    except sqlite3.Error as e:
        error_msg = f"Failed to insert initial data: {e}"
        logger.error(error_msg)
        raise DatabaseError(error_msg, operation="insert_initial_data", error_code="DB003")


def validate_database_structure(db_path: Path) -> bool:
    """
    Validate that database structure is correct.
    
    Args:
        db_path: Path to SQLite database file
        
    Returns:
        bool: True if structure is valid
    """
    try:
        logger.info("Validating database structure...")
        
        expected_tables = [
            'frames', 'alerts', 'telemetry', 'system_logs', 
            'performance_metrics', 'vector_embeddings', 'configuration'
        ]
        
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            
            # Check if all expected tables exist
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            existing_tables = [row[0] for row in cursor.fetchall()]
            
            missing_tables = set(expected_tables) - set(existing_tables)
            if missing_tables:
                logger.error(f"Missing tables: {missing_tables}")
                return False
            
            # Check if foreign key constraints are working
            cursor.execute("PRAGMA foreign_key_check")
            fk_violations = cursor.fetchall()
            if fk_violations:
                logger.error(f"Foreign key violations: {fk_violations}")
                return False
            
            # Validate table structures by performing sample operations
            test_queries = [
                "SELECT COUNT(*) FROM frames",
                "SELECT COUNT(*) FROM alerts", 
                "SELECT COUNT(*) FROM telemetry",
                "SELECT COUNT(*) FROM system_logs",
                "SELECT COUNT(*) FROM performance_metrics",
                "SELECT COUNT(*) FROM vector_embeddings",
                "SELECT COUNT(*) FROM configuration",
            ]
            
            for query in test_queries:
                cursor.execute(query)
                cursor.fetchone()
            
            logger.info("Database structure validation passed")
            return True
            
    except sqlite3.Error as e:
        logger.error(f"Database structure validation failed: {e}")
        return False


def get_database_info(db_path: Path) -> dict:
    """
    Get database information and statistics.
    
    Args:
        db_path: Path to SQLite database file
        
    Returns:
        dict: Database information
    """
    try:
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            
            # Get table counts
            table_counts = {}
            tables = ['frames', 'alerts', 'telemetry', 'system_logs', 
                     'performance_metrics', 'vector_embeddings', 'configuration']
            
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                table_counts[table] = cursor.fetchone()[0]
            
            # Get database file size
            file_size = db_path.stat().st_size if db_path.exists() else 0
            
            # Get database version info
            cursor.execute("SELECT sqlite_version()")
            sqlite_version = cursor.fetchone()[0]
            
            return {
                "database_path": str(db_path),
                "file_size_bytes": file_size,
                "sqlite_version": sqlite_version,
                "table_counts": table_counts,
                "created_at": get_timestamp(),
            }
            
    except sqlite3.Error as e:
        logger.error(f"Failed to get database info: {e}")
        return {"error": str(e)}


def main():
    """Main function to initialize the database."""
    try:
        logger.info("Starting database initialization...")
        
        # Get settings
        settings = get_settings()
        db_path = settings.sqlite_db_path
        
        logger.info(f"Initializing database at: {db_path}")
        
        # Create schema
        create_database_schema(db_path)
        
        # Insert initial data
        insert_initial_data(db_path)
        
        # Validate structure
        if not validate_database_structure(db_path):
            raise DatabaseError("Database structure validation failed")
        
        # Get and display database info
        db_info = get_database_info(db_path)
        logger.info("Database initialization completed successfully!")
        logger.info(f"Database info: {db_info}")
        
        print("\n" + "="*50)
        print("✅ DATABASE INITIALIZATION SUCCESSFUL")
        print("="*50)
        print(f"Database path: {db_path}")
        print(f"SQLite version: {db_info.get('sqlite_version', 'Unknown')}")
        print(f"File size: {db_info.get('file_size_bytes', 0)} bytes")
        print("\nTable counts:")
        for table, count in db_info.get('table_counts', {}).items():
            print(f"  - {table}: {count} records")
        print("\nDatabase is ready for use!")
        print("="*50)
        
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        print("\n" + "="*50)
        print("❌ DATABASE INITIALIZATION FAILED")
        print("="*50)
        print(f"Error: {e}")
        print("\nPlease check the logs and fix any issues.")
        print("="*50)
        sys.exit(1)


if __name__ == "__main__":
    main()