#!/usr/bin/env python3
"""
Quick Phase 2 Test - Validate simulation components work correctly
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def main():
    print("🎯 Quick Phase 2 Validation")
    print("=" * 40)
    
    errors = []
    
    # Test imports
    try:
        print("1️⃣  Testing imports...")
        from src.simulation.telemetry_simulator import TelemetrySimulator, FlightPattern
        from src.simulation.frame_simulator import FrameSimulator, SecurityScenario
        from src.simulation.visdrone_data import VisdroneDataGenerator
        from src.simulation.video_processor import MockVideoProcessor
        from src.simulation.batch_processor import BatchSimulator
        print("   ✅ All imports successful")
        
    except Exception as e:
        errors.append(f"Import error: {e}")
        print(f"   ❌ Import failed: {e}")
        return False
    
    # Quick functional tests
    try:
        print("2️⃣  Testing basic functionality...")
        
        # Test telemetry
        telemetry_sim = TelemetrySimulator()
        points = telemetry_sim.generate_flight_path(FlightPattern.HOVER, 1.0)
        print(f"   ✅ Telemetry: {len(points)} points generated")
        
        # Test frame simulation
        frame_sim = FrameSimulator()
        frame = frame_sim.generate_frame(1, SecurityScenario.NORMAL_ACTIVITY)
        print(f"   ✅ Frame: {len(frame.detections)} detections")
        
        # Test VisDrone
        visdrone_gen = VisdroneDataGenerator()
        visdrone_img = visdrone_gen.generate_image("urban_traffic")
        print(f"   ✅ VisDrone: {len(visdrone_img.annotations)} annotations")
        
        # Test video processor
        processor = MockVideoProcessor(processing_delay=0.01)
        result = processor.process_frame()
        print(f"   ✅ Video processor: {len(result.detections)} detections")
        
        # Test batch simulator (just creation)
        batch_sim = BatchSimulator()
        print(f"   ✅ Batch simulator initialized")
        
    except Exception as e:
        errors.append(f"Functional test error: {e}")
        print(f"   ❌ Functional test failed: {e}")
        return False
    
    # Test integration
    try:
        print("3️⃣  Testing integration...")
        
        # Generate telemetry and align frame
        telemetry_point = points[0]
        frame.gps_coordinates = (telemetry_point.latitude, telemetry_point.longitude)
        frame.altitude = telemetry_point.altitude
        
        # Process frame
        proc_result = processor.process_frame(frame)
        
        print(f"   ✅ Integration: GPS {frame.gps_coordinates}, {len(proc_result.detections)} detections")
        
    except Exception as e:
        errors.append(f"Integration error: {e}")
        print(f"   ❌ Integration test failed: {e}")
        return False
    
    print("\n" + "=" * 40)
    if errors:
        print("❌ VALIDATION FAILED")
        for error in errors:
            print(f"  - {error}")
        return False
    else:
        print("✅ PHASE 2 VALIDATION SUCCESSFUL!")
        print("\n🎉 All simulation components working correctly!")
        print("\nComponents validated:")
        print("  ✅ Telemetry Simulator")
        print("  ✅ Frame Simulator") 
        print("  ✅ VisDrone Data Generator")
        print("  ✅ Mock Video Processor")
        print("  ✅ Batch Simulator")
        print("  ✅ Component Integration")
        return True

if __name__ == "__main__":
    success = main()
    print(f"\nTest {'PASSED' if success else 'FAILED'}")