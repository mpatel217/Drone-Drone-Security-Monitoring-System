#!/usr/bin/env python3
"""
Motion Analysis Runner

This script provides a clean interface to run the motion detection and analysis system.
It focuses on background subtraction, motion tracking, and behavior analysis.
"""

import sys
import os
from pathlib import Path

# Add parent directory to path to access existing modules
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))

def run_motion_analysis():
    """Run the motion detection and analysis system."""
    print("FLYTBASE Motion Analysis System")
    print("=" * 50)
    
    try:
        # Import the existing detailed frame analysis system (contains motion detection)
        from systems.detailed_frame_analysis import main as detailed_main
        
        print("Starting motion analysis system...")
        print("This system provides:")
        print("- Background subtraction (MOG2)")
        print("- Motion blob detection")
        print("- Movement tracking")
        print("- Frame-by-frame bounding box analysis")
        print("- Threat level classification")
        print()
        
        # Run the main detailed analysis system
        detailed_main()
        
    except ImportError as e:
        print(f"Error importing motion system: {e}")
        print("Make sure all dependencies are installed.")
        print("Run: pip install -r requirements.txt")
        return False
        
    except Exception as e:
        print(f"Error running motion analysis: {e}")
        return False
    
    return True

def main():
    """Main entry point."""
    success = run_motion_analysis()
    
    if not success:
        print("\nMotion analysis system failed to start.")
        print("Check the error messages above for troubleshooting.")
    
    print("\nPress Enter to exit...")
    try:
        input()
    except:
        pass

if __name__ == "__main__":
    main()