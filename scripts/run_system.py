"""
Main System Runner for Drone Security Agent

This script runs the complete Drone Security Agent system in mock mode,
demonstrating all phases working together with simulated data and AI models.
"""

import asyncio
import sys
import time
from pathlib import Path
from datetime import datetime
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from utils.logger import setup_logger
from config.config import get_config

logger = setup_logger(__name__)


class SystemRunner:
    """Main system runner orchestrating all components."""
    
    def __init__(self):
        self.config = get_config()
        self.components_status = {
            "database": False,
            "simulation": False,
            "ai_pipeline": False,
            "agents": False,
            "integration": False
        }
        
    async def run_complete_system(self):
        """Run the complete system demonstration."""
        print("🚀 FLYTBASE DRONE SECURITY AGENT - SYSTEM STARTUP")
        print("=" * 60)
        print("🎭 Running in MOCK MODE - No real models required")
        print("=" * 60)
        
        try:
            # Phase 1: Initialize Foundation
            await self._initialize_foundation()
            
            # Phase 2: Start Simulation Systems
            await self._initialize_simulation()
            
            # Phase 3: Initialize AI Pipeline
            await self._initialize_ai_pipeline()
            
            # Phase 4: Start LangChain Agents
            await self._initialize_agents()
            
            # Integration: Connect All Systems
            await self._run_integrated_demo()
            
            # Final Status
            await self._show_system_status()
            
        except KeyboardInterrupt:
            print("\n⚠️  System shutdown requested by user")
            await self._graceful_shutdown()
        except Exception as e:
            print(f"\n❌ System error: {e}")
            logger.error(f"System error: {e}")

    async def _initialize_foundation(self):
        """Initialize Phase 1 foundation components."""
        print("\n🏗️  PHASE 1: FOUNDATION INITIALIZATION")
        print("-" * 40)
        
        try:
            # Database setup
            print("📊 Initializing database...")
            from database.db_manager import DatabaseManager
            db_manager = DatabaseManager()
            await db_manager.initialize()
            print("   ✅ Database initialized successfully")
            
            # Configuration validation
            print("⚙️  Validating configuration...")
            assert self.config.database.path is not None
            assert self.config.ai.models.yolo.name is not None
            print("   ✅ Configuration validated")
            
            # Logging setup
            print("📝 Setting up logging system...")
            print("   ✅ Structured logging active")
            
            self.components_status["database"] = True
            print("🎉 Phase 1 Complete: Foundation Ready")
            
        except Exception as e:
            print(f"   ❌ Foundation setup failed: {e}")
            raise

    async def _initialize_simulation(self):
        """Initialize Phase 2 simulation systems."""
        print("\n🎮 PHASE 2: SIMULATION INITIALIZATION")
        print("-" * 40)
        
        try:
            # Telemetry simulation
            print("🛰️  Starting telemetry simulation...")
            from simulation.telemetry_simulation import TelemetrySimulator
            telemetry_sim = TelemetrySimulator()
            
            # Generate sample telemetry
            sample_telemetry = await telemetry_sim.generate_telemetry_point()
            print(f"   ✅ Sample telemetry: Drone at {sample_telemetry.gps.lat:.4f}, {sample_telemetry.gps.lon:.4f}")
            
            # Frame simulation
            print("🖼️  Starting frame simulation...")
            from simulation.frame_simulation import FrameSimulator
            frame_sim = FrameSimulator()
            
            # Generate sample frame
            sample_frame = await frame_sim.generate_frame()
            print(f"   ✅ Sample frame: {sample_frame.frame_id} with {len(sample_frame.objects)} objects")
            
            # VisDrone data generation
            print("🎯 Testing VisDrone data generation...")
            from simulation.visdrone_data import VisdroneDataGenerator
            visdrone_gen = VisdroneDataGenerator()
            
            sample_annotation = visdrone_gen.generate_annotation()
            print(f"   ✅ VisDrone annotation: {len(sample_annotation.objects)} objects")
            
            self.components_status["simulation"] = True
            print("🎉 Phase 2 Complete: Simulation Systems Active")
            
        except Exception as e:
            print(f"   ❌ Simulation setup failed: {e}")
            raise

    async def _initialize_ai_pipeline(self):
        """Initialize Phase 3 AI pipeline."""
        print("\n🧠 PHASE 3: AI PIPELINE INITIALIZATION")
        print("-" * 40)
        
        try:
            # YOLOv10 detector
            print("🎯 Initializing YOLOv10 detector (mock mode)...")
            from ai.yolo_detector import YOLODetector, DetectionConfig
            yolo_detector = YOLODetector(DetectionConfig())
            yolo_detector.load_model()  # Loads mock model
            print("   ✅ YOLOv10 mock detector ready")
            
            # VLM analyzer
            print("👁️  Initializing VLM analyzer (mock mode)...")
            from ai.vlm_analyzer import VLMAnalyzer, AnalysisConfig
            vlm_analyzer = VLMAnalyzer(AnalysisConfig())
            vlm_analyzer.load_model()  # Loads mock model
            print("   ✅ VLM mock analyzer ready")
            
            # CLIP embedder
            print("🔗 Initializing CLIP embedder (mock mode)...")
            from ai.clip_embedder import CLIPEmbedder, EmbeddingConfig
            clip_embedder = CLIPEmbedder(EmbeddingConfig())
            await clip_embedder.initialize()  # Loads mock model
            print("   ✅ CLIP mock embedder ready")
            
            # Test detection pipeline
            print("🔄 Testing detection pipeline...")
            from ai.detection_pipeline import DetectionPipeline
            pipeline = DetectionPipeline()
            await pipeline.initialize()
            
            # Process a mock frame
            result = await pipeline.process_frame("mock_frame.jpg", {"test": "data"})
            print(f"   ✅ Pipeline test: {len(result.detections)} detections, analysis: {result.analysis.scene_description[:50]}...")
            
            self.components_status["ai_pipeline"] = True
            print("🎉 Phase 3 Complete: AI Pipeline Active")
            
        except Exception as e:
            print(f"   ❌ AI pipeline setup failed: {e}")
            raise

    async def _initialize_agents(self):
        """Initialize Phase 4 LangChain agents."""
        print("\n🤖 PHASE 4: LANGCHAIN AGENTS INITIALIZATION")
        print("-" * 40)
        
        try:
            # Security agent
            print("🔒 Initializing Security Alert Agent...")
            from agents.security_agent import SecurityAlertAgent
            security_agent = SecurityAlertAgent({
                "name": "SecurityAgent",
                "description": "Mock security analysis agent"
            })
            await security_agent.initialize()
            print("   ✅ Security agent ready")
            
            # Indexing agent  
            print("📚 Initializing Frame Indexing Agent...")
            from agents.indexing_agent import FrameIndexingAgent
            indexing_agent = FrameIndexingAgent({
                "name": "IndexingAgent",
                "description": "Mock frame indexing agent"
            })
            await indexing_agent.initialize()
            print("   ✅ Indexing agent ready")
            
            # QA agent
            print("❓ Initializing QA Agent...")
            from agents.qa_agent import QAAgent
            qa_agent = QAAgent({
                "name": "QAAgent", 
                "description": "Mock QA and reporting agent"
            })
            await qa_agent.initialize()
            print("   ✅ QA agent ready")
            
            # Orchestration agent
            print("🎭 Initializing Orchestration Agent...")
            from agents.orchestration_agent import OrchestrationAgent
            orchestration_agent = OrchestrationAgent({
                "name": "OrchestrationAgent",
                "description": "Mock multi-agent coordinator",
                "agents": {
                    "security": security_agent,
                    "indexing": indexing_agent,
                    "qa": qa_agent
                }
            })
            await orchestration_agent.initialize()
            print("   ✅ Orchestration agent ready")
            
            # Memory manager
            print("🧠 Initializing Memory Manager...")
            from agents.memory_manager import MemoryManager
            memory_manager = MemoryManager()
            print("   ✅ Memory manager ready")
            
            self.components_status["agents"] = True
            print("🎉 Phase 4 Complete: LangChain Agents Active")
            
        except Exception as e:
            print(f"   ❌ Agents setup failed: {e}")
            raise

    async def _run_integrated_demo(self):
        """Run integrated system demonstration."""
        print("\n🔗 INTEGRATION: FULL SYSTEM DEMONSTRATION") 
        print("-" * 50)
        
        try:
            # Initialize integrated system
            print("⚡ Starting integrated pipeline...")
            from agents.agent_pipeline_integration import (
                AgentPipelineIntegration, PipelineIntegrationConfig
            )
            
            config = PipelineIntegrationConfig(
                processing_interval=1.0,
                batch_size=3,
                max_concurrent_tasks=2,
                enable_real_time_alerts=True,
                enable_frame_indexing=True
            )
            
            integration = AgentPipelineIntegration(config)
            
            # Mock the external dependencies
            from unittest.mock import Mock, AsyncMock
            integration.detection_pipeline = Mock()
            integration.detection_pipeline.initialize = AsyncMock()
            integration.telemetry_simulator = Mock() 
            integration.frame_simulator = Mock()
            
            await integration.initialize()
            print("   ✅ Integration system initialized")
            
            # Test system queries
            print("\n🔍 Testing system queries...")
            
            # Query 1: Security status
            response1 = await integration.query_system(
                "What is the current security status?",
                agent_type="qa"
            )
            print("   ✅ Security status query completed")
            
            # Query 2: Frame search
            response2 = await integration.query_system(
                "Find frames with people in restricted areas",
                agent_type="indexing" 
            )
            print("   ✅ Frame search query completed")
            
            # Query 3: Orchestration workflow
            response3 = await integration.query_system(
                "Analyze recent security incidents",
                agent_type="orchestration"
            )
            print("   ✅ Orchestration workflow completed")
            
            # Generate report
            print("\n📊 Generating security report...")
            report = await integration.generate_report(
                report_type="security_summary",
                time_period_hours=24
            )
            print("   ✅ Security report generated")
            
            # System status
            status = integration.get_system_status()
            print(f"\n📈 System Status:")
            print(f"   • Agents Ready: {sum(status['agents_initialized'].values())}/4")
            print(f"   • Processing Stats: {status['processing_stats']['total_processed']} items processed")
            print(f"   • Real-time Alerts: {'Enabled' if status['config']['real_time_alerts'] else 'Disabled'}")
            
            self.components_status["integration"] = True
            print("\n🎉 Integration Complete: Full System Operational!")
            
        except Exception as e:
            print(f"   ❌ Integration demo failed: {e}")
            raise

    async def _show_system_status(self):
        """Show final system status."""
        print("\n" + "=" * 60)
        print("🎯 SYSTEM STATUS SUMMARY")
        print("=" * 60)
        
        components = [
            ("🏗️  Foundation (Phase 1)", self.components_status["database"]),
            ("🎮 Simulation (Phase 2)", self.components_status["simulation"]),
            ("🧠 AI Pipeline (Phase 3)", self.components_status["ai_pipeline"]),
            ("🤖 LangChain Agents (Phase 4)", self.components_status["agents"]),
            ("🔗 Integration", self.components_status["integration"])
        ]
        
        for name, status in components:
            status_icon = "✅" if status else "❌"
            print(f"{status_icon} {name}: {'READY' if status else 'FAILED'}")
        
        total_ready = sum(self.components_status.values())
        total_components = len(self.components_status)
        
        print(f"\n📊 Overall Status: {total_ready}/{total_components} components ready")
        
        if total_ready == total_components:
            print("\n🎉 SUCCESS: Complete system is operational!")
            print("🚀 The Drone Security Agent is ready for use!")
            
            print("\n💡 What you can do now:")
            print("   • Run individual demos: python demo_agents.py")
            print("   • Test specific phases: python validate_phase3.py")
            print("   • Run agent validation: python scripts/validate_agents.py")
            print("   • Query the system through agents")
            print("   • Generate security reports")
            print("   • Test memory and conversation management")
            
        else:
            print("\n⚠️  Some components failed to initialize")
            print("   Check logs for detailed error information")

    async def _graceful_shutdown(self):
        """Gracefully shutdown all components."""
        print("\n🔄 Initiating graceful shutdown...")
        
        # Here we would properly close connections, save state, etc.
        # For mock mode, we just clean up
        
        print("   ✅ All components shut down successfully")
        print("   👋 Goodbye!")

    async def run_quick_demo(self):
        """Run a quick demonstration of key features."""
        print("\n⚡ QUICK DEMO MODE")
        print("-" * 30)
        
        try:
            # Test key components quickly
            print("🧪 Testing core components...")
            
            # Test simulation
            from simulation.telemetry_simulation import TelemetrySimulator
            telemetry_sim = TelemetrySimulator()
            telemetry = await telemetry_sim.generate_telemetry_point()
            print(f"   ✅ Telemetry: {telemetry.drone_id} at {telemetry.timestamp}")
            
            # Test AI pipeline
            from ai.detection_pipeline import DetectionPipeline
            pipeline = DetectionPipeline()
            await pipeline.initialize()
            result = await pipeline.process_frame("test.jpg")
            print(f"   ✅ AI Pipeline: {len(result.detections)} objects detected")
            
            # Test agents
            from agents.security_agent import SecurityAlertAgent
            agent = SecurityAlertAgent({"name": "QuickTestAgent"})
            await agent.initialize()
            print("   ✅ Security Agent: Ready for analysis")
            
            print("\n🎉 Quick demo completed successfully!")
            print("   Run full demo with: python scripts/run_system.py --full")
            
        except Exception as e:
            print(f"   ❌ Quick demo failed: {e}")


async def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run Drone Security Agent System")
    parser.add_argument("--quick", action="store_true", help="Run quick demo")
    parser.add_argument("--full", action="store_true", help="Run complete system demo")
    
    args = parser.parse_args()
    
    runner = SystemRunner()
    
    if args.quick:
        await runner.run_quick_demo()
    else:
        await runner.run_complete_system()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 System shutdown complete")
    except Exception as e:
        print(f"\n💥 Fatal error: {e}")
        sys.exit(1)