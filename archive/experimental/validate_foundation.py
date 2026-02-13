#!/usr/bin/env python3
"""
Quick validation script for foundation components.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def main():
    print("🔍 Validating Drone Security Agent Foundation Components")
    print("=" * 60)
    
    errors = []
    
    # Test 1: Configuration Management
    try:
        print("1️⃣  Testing Configuration Management...")
        from src.config.settings import DroneSettings, get_settings
        from src.config.constants import APP_NAME, SUPPORTED_YOLO_MODELS
        
        settings = DroneSettings(debug=True, simulation_mode=True)
        print(f"   ✅ Settings created: {settings.app_name}")
        print(f"   ✅ Constants loaded: {len(SUPPORTED_YOLO_MODELS)} YOLO models")
        
        # Test validation
        warnings = settings.validate_configuration()
        print(f"   ✅ Configuration validation: {len(warnings)} warnings")
        
    except Exception as e:
        errors.append(f"Configuration: {e}")
        print(f"   ❌ Configuration failed: {e}")
    
    # Test 2: Database Components
    try:
        print("2️⃣  Testing Database System...")
        import tempfile
        import sqlite3
        from scripts.init_database import create_database_schema, insert_initial_data
        
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp_db:
            db_path = Path(tmp_db.name)
        
        # Test schema creation
        create_database_schema(db_path)
        print(f"   ✅ Database schema created: {db_path.exists()}")
        
        # Test initial data
        insert_initial_data(db_path)
        
        # Verify tables
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            print(f"   ✅ Tables created: {len(tables)} tables")
            
            cursor.execute("SELECT COUNT(*) FROM configuration")
            config_count = cursor.fetchone()[0]
            print(f"   ✅ Initial data inserted: {config_count} config entries")
        
        # Cleanup
        db_path.unlink()
        
    except Exception as e:
        errors.append(f"Database: {e}")
        print(f"   ❌ Database failed: {e}")
    
    # Test 3: Utility Functions
    try:
        print("3️⃣  Testing Utility Functions...")
        from src.utils.validators import validate_frame_data, validate_gps_coordinates
        from src.utils.helpers import get_timestamp, format_duration
        from src.utils.exceptions import ValidationError
        
        # Test timestamp generation
        timestamp = get_timestamp()
        print(f"   ✅ Timestamp generation: {timestamp}")
        
        # Test duration formatting
        duration_str = format_duration(125.5)
        print(f"   ✅ Duration formatting: {duration_str}")
        
        # Test GPS validation
        validate_gps_coordinates(37.7749, -122.4194)
        print("   ✅ GPS coordinate validation")
        
        # Test frame validation
        test_frame = {
            "frame_id": 1,
            "timestamp": timestamp,
            "description": "Test frame for validation check"
        }
        validate_frame_data(test_frame)
        print("   ✅ Frame data validation")
        
        # Test exception handling
        try:
            validate_gps_coordinates(999, 999)  # Invalid coordinates
        except ValidationError:
            print("   ✅ Exception handling working")
        
    except Exception as e:
        errors.append(f"Utilities: {e}")
        print(f"   ❌ Utilities failed: {e}")
    
    # Test 4: Logging System
    try:
        print("4️⃣  Testing Logging System...")
        from src.utils.logging_config import setup_logging, get_logger
        
        # Setup logging
        logger = setup_logging(log_level="INFO", enable_console=True, enable_json=False)
        print("   ✅ Logging system initialized")
        
        # Test logger creation
        test_logger = get_logger("test.component")
        test_logger.info("Test log message from foundation validation")
        print("   ✅ Logger creation and message logging")
        
    except Exception as e:
        errors.append(f"Logging: {e}")
        print(f"   ❌ Logging failed: {e}")
    
    # Summary
    print("\n" + "=" * 60)
    if errors:
        print("❌ VALIDATION FAILED")
        print("Errors found:")
        for error in errors:
            print(f"  - {error}")
        print("\nPlease fix these errors before proceeding.")
        return False
    else:
        print("✅ ALL FOUNDATION COMPONENTS VALIDATED SUCCESSFULLY!")
        print("\n🎉 Ready to proceed to Phase 2: Data Simulation")
        print("\nFoundation Components Working:")
        print("  ✅ Configuration Management (Pydantic settings)")
        print("  ✅ Database System (SQLite with schema)")
        print("  ✅ Utility Functions (validation, helpers)")
        print("  ✅ Logging System (structured logging)")
        print("  ✅ Error Handling (custom exceptions)")
        return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)