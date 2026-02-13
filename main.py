#!/usr/bin/env python3
"""
FLYTBASE Drone Security System - Main Entry Point

This is the primary entry point for the FLYTBASE Drone Security System.
It provides a user-friendly interface to access all system capabilities.

Usage:
    python main.py                          # Interactive menu
    python main.py --production            # Run production detection system  
    python main.py --motion                # Run motion analysis system
    python main.py --detailed              # Run detailed AI analysis system
    python main.py --process-video <path>  # Process specific video file
    python main.py --demo                  # Run system demo
    python main.py --help                  # Show help information
"""

import sys
import os
import argparse
from pathlib import Path

# Add current directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

def show_banner():
    """Display the FLYTBASE banner."""
    banner = """
================================================================
                FLYTBASE DRONE SECURITY SYSTEM                
                                                               
  Advanced AI-Powered Surveillance & Detection Platform       
                                                              
  Features:                                                   
  - Real-time Object Detection (YOLO)                        
  - Vision-Language Model Analysis                           
  - Semantic Frame Indexing (CLIP)                           
  - Motion Detection & Tracking                              
  - Multi-Modal AI Integration                               
  - Automated Security Alerts                                
================================================================
"""
    print(banner)

def show_main_menu():
    """Display the main menu options."""
    menu = """
Select a system to run:

1. Production Detection System
   - Real-time object detection with YOLO
   - Calibrated thresholds for security applications
   - Automated alert generation

2. Motion Analysis System  
   - Background subtraction (MOG2)
   - Motion tracking and behavioral analysis
   - Frame-by-frame threat assessment

3. Comprehensive AI Analysis
   - Multi-modal AI pipeline (YOLO + VLM + CLIP)
   - Contextual scene understanding
   - Semantic search capabilities

4. Process Video File
   - Upload and analyze your own video
   - Generate detailed reports
   - Interactive frame querying

5. Integration Demos
   - Basic detection demo
   - Motion tracking demo
   - AI integration showcase

6. System Information
   - View system status
   - Check dependencies
   - Performance metrics

0. Exit

Enter your choice (0-6): """
    return input(menu).strip()

def run_production_system():
    """Run the production detection system."""
    print("Starting Production Detection System...")
    try:
        from examples.run_production_system import main as production_main
        production_main()
    except ImportError as e:
        print(f"Error: {e}")
        print("Make sure all dependencies are installed: pip install -r requirements.txt")
    except Exception as e:
        print(f"System error: {e}")

def run_motion_analysis():
    """Run the motion analysis system."""
    print("Starting Motion Analysis System...")
    try:
        from examples.run_motion_analysis import main as motion_main
        motion_main()
    except ImportError as e:
        print(f"Error: {e}")
        print("Make sure all dependencies are installed: pip install -r requirements.txt")
    except Exception as e:
        print(f"System error: {e}")

def run_detailed_analysis():
    """Run the detailed AI analysis system."""
    print("Starting Comprehensive AI Analysis...")
    try:
        from examples.run_detailed_analysis import main as detailed_main
        detailed_main()
    except ImportError as e:
        print(f"Error: {e}")
        print("Make sure all dependencies are installed: pip install -r requirements.txt")
    except Exception as e:
        print(f"System error: {e}")

def process_video_file():
    """Process a user-specified video file."""
    print("Video Processing System")
    print("-" * 30)
    
    video_path = input("Enter video file path (or press Enter for demo): ").strip()
    
    try:
        if video_path:
            from examples.process_real_video import main as process_main
            sys.argv = ['process_real_video.py', video_path]
            process_main()
        else:
            from examples.process_real_video import main as process_main
            sys.argv = ['process_real_video.py', '--demo']
            process_main()
    except ImportError as e:
        print(f"Error: {e}")
        print("Make sure all dependencies are installed: pip install -r requirements.txt")
    except Exception as e:
        print(f"System error: {e}")

def show_integration_demos():
    """Show integration demo menu."""
    demo_menu = """
Integration Demos:

1. Basic Detection Demo
   - Core YOLO object detection
   - Calibrated security thresholds

2. Motion Tracking Demo
   - Background subtraction
   - Movement pattern analysis

3. AI Integration Demo
   - Full multi-modal pipeline
   - Advanced scene understanding

4. Back to Main Menu

Enter demo choice (1-4): """
    
    choice = input(demo_menu).strip()
    
    if choice == '1':
        print("Starting Basic Detection Demo...")
        try:
            from examples.integration_demos.demo_basic_detection import main as demo_main
            demo_main()
        except Exception as e:
            print(f"Demo error: {e}")
            
    elif choice == '2':
        print("Starting Motion Tracking Demo...")
        try:
            from examples.integration_demos.demo_motion_tracking import main as demo_main
            demo_main()
        except Exception as e:
            print(f"Demo error: {e}")
            
    elif choice == '3':
        print("Starting AI Integration Demo...")
        try:
            from examples.integration_demos.demo_ai_integration import main as demo_main
            demo_main()
        except Exception as e:
            print(f"Demo error: {e}")
            
    elif choice == '4':
        return
    else:
        print("Invalid choice. Please try again.")

def show_system_info():
    """Display system information and status."""
    print("FLYTBASE System Information")
    print("=" * 40)
    
    # Check Python version
    print(f"Python Version: {sys.version}")
    print(f"Platform: {sys.platform}")
    
    # Check key dependencies
    dependencies = [
        'torch', 'ultralytics', 'cv2', 'numpy', 
        'transformers', 'PIL', 'requests'
    ]
    
    print("\nDependency Status:")
    for dep in dependencies:
        try:
            __import__(dep)
            print(f"  [OK] {dep}: Available")
        except ImportError:
            print(f"  [MISSING] {dep}: Missing")
    
    # Check data directories
    print("\nData Directories:")
    dirs = ['videos', 'data/models', 'data/databases', 'logs']
    for dir_path in dirs:
        full_path = Path(dir_path)
        if full_path.exists():
            print(f"  [OK] {dir_path}: Exists")
        else:
            print(f"  [WARNING] {dir_path}: Missing")
    
    # Show example commands
    print("\nExample Commands:")
    print("  python main.py --production")
    print("  python main.py --motion") 
    print("  python main.py --detailed")
    print("  python main.py --process-video path/to/video.mp4")
    print("  python main.py --demo")
    
    print("\nFor more information, see README.md")

def run_interactive_mode():
    """Run the interactive menu system."""
    while True:
        show_banner()
        choice = show_main_menu()
        
        if choice == '0':
            print("Goodbye! Thank you for using FLYTBASE.")
            break
        elif choice == '1':
            run_production_system()
        elif choice == '2':
            run_motion_analysis()
        elif choice == '3':
            run_detailed_analysis()
        elif choice == '4':
            process_video_file()
        elif choice == '5':
            show_integration_demos()
        elif choice == '6':
            show_system_info()
        else:
            print("Invalid choice. Please enter a number between 0-6.")
        
        print("\n" + "="*60)
        input("Press Enter to continue...")

def main():
    """Main entry point with argument parsing."""
    parser = argparse.ArgumentParser(
        description="FLYTBASE Drone Security System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                          # Interactive menu
  python main.py --production            # Production detection
  python main.py --motion                # Motion analysis
  python main.py --detailed              # Full AI analysis
  python main.py --process-video video.mp4  # Process video
  python main.py --demo                  # Run demo
  python main.py --info                  # System information
        """
    )
    
    parser.add_argument('--production', action='store_true',
                       help='Run production detection system')
    parser.add_argument('--motion', action='store_true',
                       help='Run motion analysis system')
    parser.add_argument('--detailed', action='store_true',
                       help='Run detailed AI analysis system')
    parser.add_argument('--process-video', metavar='PATH',
                       help='Process specified video file')
    parser.add_argument('--demo', action='store_true',
                       help='Run system demonstration')
    parser.add_argument('--info', action='store_true',
                       help='Show system information')
    
    args = parser.parse_args()
    
    # Handle command line arguments
    if args.production:
        show_banner()
        run_production_system()
    elif args.motion:
        show_banner()
        run_motion_analysis()
    elif args.detailed:
        show_banner()
        run_detailed_analysis()
    elif args.process_video:
        show_banner()
        print(f"Processing video: {args.process_video}")
        try:
            from examples.process_real_video import process_user_video
            success = process_user_video(args.process_video)
            if not success:
                print("Video processing failed. See errors above.")
        except Exception as e:
            print(f"Error processing video: {e}")
    elif args.demo:
        show_banner()
        print("Running system demonstration...")
        try:
            from examples.process_real_video import main as demo_main
            sys.argv = ['main.py', '--demo']
            demo_main()
        except Exception as e:
            print(f"Demo error: {e}")
    elif args.info:
        show_banner()
        show_system_info()
    else:
        # No arguments provided, run interactive mode
        run_interactive_mode()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.")
    except Exception as e:
        print(f"Fatal error: {e}")
        print("If this error persists, please check the installation and dependencies.")
        sys.exit(1)