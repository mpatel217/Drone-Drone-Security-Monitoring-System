#!/usr/bin/env python3
"""
Production System Runner

This script provides a clean interface to run the production-grade detection system.
It automatically handles imports and provides a user-friendly interface.
"""

import sys
import os
from pathlib import Path

# Add parent directory to path to access existing modules
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))

def run_production_system():
    """Run the production detection system."""
    print("FLYTBASE Production Detection System")
    print("=" * 50)
    
    try:
        # Import the existing calibrated detection system
        from systems.calibrated_detection_system import main as detection_main
        
        print("Starting production detection system...")
        print("This system provides:")
        print("- Real-time object detection with YOLO")
        print("- AI-powered security analysis")
        print("- Automated alert generation")
        print("- Frame indexing and search")
        print()
        
        # Run the main detection system
        detection_main()
        
    except ImportError as e:
        print(f"Error importing detection system: {e}")
        print("Make sure all dependencies are installed.")
        print("Run: pip install -r requirements.txt")
        return False
        
    except Exception as e:
        print(f"Error running production system: {e}")
        return False
    
    return True

def main():
    """Main entry point."""
    success = run_production_system()
    
    if not success:
        print("\nProduction system failed to start.")
        print("Check the error messages above for troubleshooting.")
    
    print("\nPress Enter to exit...")
    try:
        input()
    except:
        pass

if __name__ == "__main__":
    main()