#!/usr/bin/env python3
"""
Detailed Analysis Runner

This script provides a clean interface to run the comprehensive integrated security system.
It combines YOLO detection, VLM analysis, CLIP embeddings, and behavioral analysis.
"""

import sys
import os
from pathlib import Path

# Add parent directory to path to access existing modules
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))

def run_detailed_analysis():
    """Run the comprehensive detailed analysis system."""
    print("FLYTBASE Comprehensive Analysis System")
    print("=" * 50)
    
    try:
        # Import the existing integrated drone security system
        from systems.integrated_drone_security_system import main as integrated_main
        
        print("Starting comprehensive analysis system...")
        print("This system provides:")
        print("- Multi-modal AI analysis (YOLO + VLM + CLIP)")
        print("- Contextual scene understanding")
        print("- Semantic frame indexing")
        print("- Behavioral pattern recognition")
        print("- Threat level assessment")
        print("- Security alert generation")
        print()
        
        # Run the main integrated system
        integrated_main()
        
    except ImportError as e:
        print(f"Error importing analysis system: {e}")
        print("Make sure all dependencies are installed.")
        print("Run: pip install -r requirements.txt")
        return False
        
    except Exception as e:
        print(f"Error running detailed analysis: {e}")
        return False
    
    return True

def main():
    """Main entry point."""
    success = run_detailed_analysis()
    
    if not success:
        print("\nDetailed analysis system failed to start.")
        print("Check the error messages above for troubleshooting.")
    
    print("\nPress Enter to exit...")
    try:
        input()
    except:
        pass

if __name__ == "__main__":
    main()