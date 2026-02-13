#!/usr/bin/env python3
"""
Test runner script for Drone Security Agent.

This script runs the test suite and provides summary information
about test results, coverage, and any issues found.
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))


def run_tests(test_type="all", verbose=False, coverage=False):
    """
    Run test suite with specified options.
    
    Args:
        test_type: Type of tests to run ("unit", "integration", "all")
        verbose: Enable verbose output
        coverage: Enable coverage reporting
    """
    print("🚀 Running Drone Security Agent Tests")
    print("=" * 50)
    
    # Base pytest command
    cmd = ["python", "-m", "pytest"]
    
    # Add test directory based on type
    if test_type == "unit":
        cmd.append("tests/unit/")
        print("📋 Running unit tests only...")
    elif test_type == "integration":
        cmd.append("tests/integration/")
        print("🔗 Running integration tests only...")
    elif test_type == "all":
        cmd.append("tests/")
        print("🎯 Running all tests...")
    else:
        print(f"❌ Unknown test type: {test_type}")
        return False
    
    # Add options
    if verbose:
        cmd.append("-v")
    
    if coverage:
        cmd.extend(["--cov=src", "--cov-report=html", "--cov-report=term-missing"])
    
    # Add additional pytest options
    cmd.extend([
        "--tb=short",           # Shorter traceback format
        "--strict-markers",     # Strict marker checking
        "--disable-warnings",   # Disable warnings for cleaner output
    ])
    
    print(f"🔧 Command: {' '.join(cmd)}")
    print("-" * 50)
    
    try:
        # Run tests
        result = subprocess.run(cmd, capture_output=False, text=True)
        
        print("-" * 50)
        if result.returncode == 0:
            print("✅ All tests passed!")
            if coverage:
                print("📊 Coverage report generated in htmlcov/index.html")
        else:
            print(f"❌ Tests failed with return code: {result.returncode}")
        
        return result.returncode == 0
        
    except FileNotFoundError:
        print("❌ pytest not found. Please install with: pip install pytest")
        return False
    except Exception as e:
        print(f"❌ Error running tests: {e}")
        return False


def setup_test_environment():
    """Set up test environment and dependencies."""
    print("🔧 Setting up test environment...")
    
    # Check if we're in the right directory
    if not Path("src").exists():
        print("❌ Please run this script from the project root directory")
        return False
    
    # Create necessary directories
    dirs_to_create = [
        "tests/unit",
        "tests/integration", 
        "tests/performance",
        "logs",
        "data/databases",
        "data/models",
        "reports"
    ]
    
    for dir_path in dirs_to_create:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
    
    print("✅ Test environment ready")
    return True


def validate_foundation_components():
    """Validate that foundation components are working."""
    print("🔍 Validating foundation components...")
    
    try:
        # Test configuration loading
        from src.config.settings import get_settings
        settings = get_settings()
        print(f"✅ Configuration loaded: {settings.app_name}")
        
        # Test database initialization
        from scripts.init_database import create_database_schema, get_database_info
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp_db:
            db_path = Path(tmp_db.name)
        
        try:
            create_database_schema(db_path)
            db_info = get_database_info(db_path)
            print(f"✅ Database schema created: {len(db_info.get('table_counts', {}))} tables")
        finally:
            db_path.unlink(missing_ok=True)
        
        # Test logging setup
        from src.utils.logging_config import setup_drone_agent_logging
        logger = setup_drone_agent_logging()
        logger.info("Test log message")
        print("✅ Logging system initialized")
        
        # Test utilities
        from src.utils.validators import validate_frame_data
        from src.utils.helpers import get_timestamp
        
        test_frame = {
            "frame_id": 1,
            "timestamp": get_timestamp(),
            "description": "Test frame for validation"
        }
        
        validate_frame_data(test_frame)
        print("✅ Validation and utilities working")
        
        print("🎉 All foundation components validated successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Foundation validation failed: {e}")
        return False


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Run Drone Security Agent tests")
    parser.add_argument(
        "--type", 
        choices=["unit", "integration", "all"], 
        default="all",
        help="Type of tests to run"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--coverage", "-c",
        action="store_true", 
        help="Enable coverage reporting"
    )
    parser.add_argument(
        "--setup-only",
        action="store_true",
        help="Only set up test environment, don't run tests"
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Only validate foundation components, don't run tests"
    )
    
    args = parser.parse_args()
    
    # Setup test environment
    if not setup_test_environment():
        sys.exit(1)
    
    if args.setup_only:
        print("✅ Test environment setup complete")
        return
    
    # Validate foundation components
    if not validate_foundation_components():
        sys.exit(1)
    
    if args.validate_only:
        print("✅ Foundation component validation complete")
        return
    
    # Run tests
    success = run_tests(
        test_type=args.type,
        verbose=args.verbose,
        coverage=args.coverage
    )
    
    if not success:
        sys.exit(1)
    
    print("\n🎉 Test execution completed successfully!")


if __name__ == "__main__":
    main()