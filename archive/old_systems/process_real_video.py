#!/usr/bin/env python3
"""
Real Video Processing Script

This script processes your actual video files and generates the exact outputs you want:
• Logs: "Blue Ford F150 spotted at garage, 12:00."
• Alert: "Person loitering at main gate, 00:01."  
• Indexed Frames: Queryable by time or object
"""

import sys
import os
import argparse
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def process_user_video(video_path: str):
    """Process a user's video file."""
    print(f"🎬 PROCESSING YOUR VIDEO: {video_path}")
    print("=" * 60)
    
    try:
        from video.video_processor import VideoProcessor
        
        # Check if video file exists
        if not Path(video_path).exists():
            print(f"❌ Video file not found: {video_path}")
            print("💡 Please provide the full path to your video file")
            print("💡 Supported formats: .mp4, .avi, .mov, .mkv")
            return False
        
        # Initialize processor
        processor = VideoProcessor()
        
        print("🚀 Starting video analysis...")
        print("   This may take a few minutes depending on video length...")
        print()
        
        # Process the video
        result = processor.process_video_file(video_path)
        
        if "error" not in result:
            print("✅ VIDEO PROCESSING COMPLETED!")
            print("=" * 40)
            
            # Display logs
            print(f"\n📝 VEHICLE DETECTION LOGS ({result['total_logs']} total):")
            print("-" * 40)
            for i, log in enumerate(result['logs'], 1):
                print(f"{i:2d}. {log['message']}")
                if i >= 10:  # Show first 10
                    remaining = result['total_logs'] - 10
                    if remaining > 0:
                        print(f"    ... and {remaining} more logs")
                    break
            
            # Display alerts
            print(f"\n🚨 SECURITY ALERTS ({result['total_alerts']} total):")
            print("-" * 40)
            if result['alerts']:
                for i, alert in enumerate(result['alerts'], 1):
                    print(f"{i:2d}. {alert['message']}")
            else:
                print("   No security alerts detected")
            
            # Demonstrate querying
            print(f"\n🔍 FRAME INDEXING & QUERYING:")
            print("-" * 40)
            print(f"Frames indexed: {result['frames_indexed']}")
            print()
            
            # Interactive querying
            print("🔍 Try some queries (press Enter to skip):")
            
            suggested_queries = [
                "truck",
                "person", 
                "car",
                "main gate",
                "garage",
                "parking"
            ]
            
            for query in suggested_queries:
                try:
                    user_input = input(f"   Query '{query}'? (y/n/Enter): ").strip().lower()
                    if user_input == 'y':
                        results = processor.query_indexed_frames(query, limit=5)
                        if results:
                            print(f"      Found {len(results)} results:")
                            for result_item in results:
                                print(f"        • {result_item['description']}")
                        else:
                            print(f"      No results found for '{query}'")
                        print()
                except (KeyboardInterrupt, EOFError):
                    break
            
            # Save results to file
            results_file = f"video_analysis_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            with open(results_file, 'w') as f:
                f.write(f"Video Analysis Results\n")
                f.write(f"Video: {video_path}\n")
                f.write(f"Processed: {datetime.now()}\n\n")
                
                f.write("VEHICLE DETECTION LOGS:\n")
                f.write("-" * 30 + "\n")
                for log in result['logs']:
                    f.write(f"• {log['message']}\n")
                
                f.write(f"\nSECURITY ALERTS:\n")
                f.write("-" * 30 + "\n")
                for alert in result['alerts']:
                    f.write(f"• {alert['message']}\n")
            
            print(f"💾 Results saved to: {results_file}")
            
            return True
            
        else:
            print(f"❌ Video processing failed: {result['error']}")
            return False
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("💡 Make sure all required modules are available")
        return False
        
    except Exception as e:
        print(f"❌ Processing error: {e}")
        return False


def main():
    """Main function with argument parsing."""
    parser = argparse.ArgumentParser(description="Process surveillance video files")
    parser.add_argument("video_path", nargs='?', help="Path to video file")
    parser.add_argument("--demo", action="store_true", help="Run demo mode")
    
    args = parser.parse_args()
    
    print("🚁 DRONE SECURITY AGENT - VIDEO PROCESSOR")
    print("=" * 50)
    
    if args.demo or not args.video_path:
        print("🎭 Running in demo mode...")
        print("   (No video file provided, using simulation)")
        print()
        
        try:
            from video.video_processor import create_video_demo
            result = create_video_demo()
            
            if "error" not in result:
                print("\n🎯 DEMO OUTPUTS (Sample):")
                print("• Blue Ford F150 spotted at garage, 12:00.")
                print("• Person loitering at main gate, 00:01.")
                print("• Indexed frames: Queryable by 'truck events', 'person', etc.")
                print()
                print("✅ Demo completed successfully!")
            else:
                print(f"❌ Demo failed: {result['error']}")
                
        except Exception as e:
            print(f"❌ Demo error: {e}")
    
    else:
        # Process real video
        success = process_user_video(args.video_path)
        
        if success:
            print("\n🎉 SUCCESS! Your video has been processed.")
            print("📊 You now have:")
            print("   • Vehicle detection logs with timestamps")
            print("   • Security alerts for loitering behavior")
            print("   • Searchable frame index for queries")
        else:
            print("\n❌ Video processing failed.")
            print("💡 Try running demo mode: python process_real_video.py --demo")
    
    print(f"\n👋 Press Enter to exit...")
    try:
        input()
    except:
        pass


if __name__ == "__main__":
    main()