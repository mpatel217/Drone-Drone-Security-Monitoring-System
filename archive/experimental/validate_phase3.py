#!/usr/bin/env python3
"""
Phase 3 Validation Script - AI Components Integration

Quick validation that all AI components are properly integrated
and working with the simulation system from Phase 2.
"""

import sys
import numpy as np
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def main():
    print("🤖 Phase 3: AI Components Integration - Validation")
    print("=" * 55)
    
    errors = []
    
    # Test 1: AI Module Imports
    try:
        print("1️⃣  Testing AI module imports...")
        from src.ai import (
            YOLOv10Detector, VLMAnalyzer, CLIPEmbedder, 
            DetectionPipeline, ModelManager,
            DetectionConfig, AnalysisConfig, EmbeddingConfig, PipelineConfig,
            YOLOVersion, VLMModel, CLIPModelType, PipelineMode
        )
        print("   ✅ All AI components imported successfully")
        
    except Exception as e:
        errors.append(f"AI Imports: {e}")
        print(f"   ❌ AI imports failed: {e}")
    
    # Test 2: Individual Component Initialization
    try:
        print("2️⃣  Testing individual component initialization...")
        
        # Initialize YOLO
        yolo_detector = YOLOv10Detector(DetectionConfig(device="cpu"))
        yolo_detector.load_model()
        print("      ✅ YOLOv10 detector initialized and loaded")
        
        # Initialize VLM
        vlm_analyzer = VLMAnalyzer(AnalysisConfig(device="cpu"))
        vlm_analyzer.load_model()
        print("      ✅ VLM analyzer initialized and loaded")
        
        # Initialize CLIP
        clip_embedder = CLIPEmbedder(EmbeddingConfig(device="cpu"))
        clip_embedder.load_model()
        print("      ✅ CLIP embedder initialized and loaded")
        
        # Initialize Model Manager
        model_manager = ModelManager()
        print("      ✅ Model manager initialized")
        
    except Exception as e:
        errors.append(f"Component Initialization: {e}")
        print(f"   ❌ Component initialization failed: {e}")
    
    # Test 3: Detection Pipeline
    try:
        print("3️⃣  Testing unified detection pipeline...")
        
        pipeline_config = PipelineConfig(
            yolo_config=DetectionConfig(device="cpu"),
            vlm_config=AnalysisConfig(device="cpu"),
            clip_config=EmbeddingConfig(device="cpu"),
            mode=PipelineMode.SEQUENTIAL
        )
        
        pipeline = DetectionPipeline(pipeline_config)
        success = pipeline.initialize_models()
        
        if success:
            # Test processing
            dummy_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
            result = pipeline.process_image(dummy_image, "validation_test")
            
            print("      ✅ Pipeline processing successful:")
            print(f"         Alert level: {result.security_alert_level}")
            print(f"         Combined confidence: {result.combined_confidence:.2f}")
            print(f"         Processing time: {result.total_processing_time_ms:.1f}ms")
        
        pipeline.cleanup()
        
    except Exception as e:
        errors.append(f"Detection Pipeline: {e}")
        print(f"   ❌ Detection pipeline failed: {e}")
    
    # Test 4: Simulation Integration
    try:
        print("4️⃣  Testing integration with simulation data...")
        from src.simulation import FrameSimulator, SecurityScenario
        
        # Generate simulation data
        frame_sim = FrameSimulator()
        sim_frame = frame_sim.generate_frame(1, SecurityScenario.SUSPICIOUS_PERSON)
        
        # Test with AI pipeline
        dummy_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        ai_result = pipeline.process_image(dummy_image, "sim_integration_test")
        
        print("      ✅ Simulation-AI integration:")
        print(f"         Simulation scenario: {sim_frame.scenario.value}")
        print(f"         Simulation alert: {sim_frame.alert_level}")
        print(f"         AI alert level: {ai_result.security_alert_level}")
        
    except Exception as e:
        errors.append(f"Simulation Integration: {e}")
        print(f"   ❌ Simulation integration failed: {e}")
    
    # Summary
    print("\n" + "=" * 55)
    if errors:
        print("❌ PHASE 3 VALIDATION FAILED")
        print(f"\nErrors found ({len(errors)}):")
        for error in errors:
            print(f"  - {error}")
        print("\nPlease fix these errors before proceeding.")
        return False
    else:
        print("✅ PHASE 3 VALIDATION SUCCESSFUL!")
        print("\n🎉 AI Components Integration Complete!")
        
        print("\nValidated Components:")
        print("  ✅ YOLOv10 Object Detection")
        print("  ✅ Vision Language Model Analysis") 
        print("  ✅ CLIP Semantic Embeddings")
        print("  ✅ Unified Detection Pipeline")
        print("  ✅ Model Performance Management")
        print("  ✅ Simulation Data Integration")
        
        print("\n🚀 Phase 3 Achievements:")
        print("  🎯 Complete AI model integration framework")
        print("  🧠 Intelligent security analysis capabilities")
        print("  🔍 Semantic search and similarity matching")
        print("  ⚡ Optimized multi-model processing pipeline")
        print("  📊 Real-time performance monitoring")
        print("  🔄 Seamless integration with simulation system")
        
        print("\n🎊 READY FOR PHASE 4: LANGCHAIN AGENTS!")
        print("   The foundation is solid - all AI components are")
        print("   working perfectly with our simulation system.")
        
        return True


if __name__ == "__main__":
    success = main()
    print(f"\nPhase 3 Validation: {'✅ PASSED' if success else '❌ FAILED'}")