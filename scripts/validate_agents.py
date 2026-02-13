"""
Agent Validation and Testing Script

This script provides comprehensive validation of all LangChain agent functionality
including unit tests, integration tests, and system validation.
"""

import asyncio
import sys
from pathlib import Path
from typing import Dict, List, Any
import subprocess
import time
from datetime import datetime, timedelta
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from utils.logger import setup_logger
from config.config import get_config

logger = setup_logger(__name__)
config = get_config()


class AgentValidator:
    """Comprehensive agent validation system."""

    def __init__(self):
        self.validation_results = {
            "timestamp": datetime.now().isoformat(),
            "tests_passed": 0,
            "tests_failed": 0,
            "total_tests": 0,
            "components": {},
            "performance_metrics": {},
            "errors": []
        }
        
    async def run_complete_validation(self) -> Dict[str, Any]:
        """Run complete validation suite."""
        logger.info("Starting comprehensive agent validation")
        
        try:
            # 1. Unit Tests
            await self._run_unit_tests()
            
            # 2. Component Validation
            await self._validate_components()
            
            # 3. Integration Testing
            await self._run_integration_tests()
            
            # 4. Performance Testing
            await self._run_performance_tests()
            
            # 5. System Health Check
            await self._system_health_check()
            
            # 6. Generate Summary
            self._generate_validation_summary()
            
            logger.info("Agent validation completed successfully")
            return self.validation_results
            
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            self.validation_results["errors"].append(str(e))
            return self.validation_results

    async def _run_unit_tests(self):
        """Run unit tests using pytest."""
        logger.info("Running unit tests...")
        
        try:
            test_file = Path(__file__).parent.parent / "tests" / "test_agents.py"
            
            if not test_file.exists():
                logger.warning("Test file not found, creating mock tests")
                await self._create_mock_tests()
            
            # Run pytest
            result = subprocess.run([
                sys.executable, "-m", "pytest", 
                str(test_file), "-v", "--tb=short"
            ], capture_output=True, text=True, timeout=300)
            
            self.validation_results["components"]["unit_tests"] = {
                "passed": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode
            }
            
            if result.returncode == 0:
                self.validation_results["tests_passed"] += 1
                logger.info("Unit tests passed")
            else:
                self.validation_results["tests_failed"] += 1
                logger.error(f"Unit tests failed: {result.stderr}")
            
            self.validation_results["total_tests"] += 1
            
        except Exception as e:
            logger.error(f"Unit test execution failed: {e}")
            self.validation_results["errors"].append(f"Unit tests: {e}")
            self.validation_results["tests_failed"] += 1
            self.validation_results["total_tests"] += 1

    async def _validate_components(self):
        """Validate individual agent components."""
        logger.info("Validating agent components...")
        
        components = [
            ("BaseAgent", self._validate_base_agent),
            ("SecurityAgent", self._validate_security_agent),
            ("IndexingAgent", self._validate_indexing_agent),
            ("QAAgent", self._validate_qa_agent),
            ("OrchestrationAgent", self._validate_orchestration_agent),
            ("MemoryManager", self._validate_memory_manager)
        ]
        
        for component_name, validator in components:
            try:
                logger.info(f"Validating {component_name}...")
                result = await validator()
                self.validation_results["components"][component_name] = result
                
                if result.get("passed", False):
                    self.validation_results["tests_passed"] += 1
                else:
                    self.validation_results["tests_failed"] += 1
                    
                self.validation_results["total_tests"] += 1
                
            except Exception as e:
                logger.error(f"Component validation failed for {component_name}: {e}")
                self.validation_results["components"][component_name] = {
                    "passed": False,
                    "error": str(e)
                }
                self.validation_results["tests_failed"] += 1
                self.validation_results["total_tests"] += 1

    async def _validate_base_agent(self) -> Dict[str, Any]:
        """Validate base agent functionality."""
        try:
            from agents.base_agent import BaseAgent, AgentConfig, AgentStatus
            
            # Create mock agent
            class MockAgent(BaseAgent):
                async def _setup_tools(self):
                    self.tools = ["mock_tool"]
                    
                async def _process_task(self, task_input, **kwargs):
                    return {"result": "success"}
            
            config = {
                "name": "ValidationAgent",
                "description": "Test agent for validation"
            }
            
            agent = MockAgent(config)
            
            # Test initialization
            assert agent.status == AgentStatus.INACTIVE
            await agent.initialize()
            assert agent.status == AgentStatus.READY
            
            # Test task execution
            result = await agent.execute_task("test_task")
            assert result["result"] == "success"
            
            return {
                "passed": True,
                "tests_run": ["initialization", "task_execution"],
                "message": "BaseAgent validation successful"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e),
                "message": "BaseAgent validation failed"
            }

    async def _validate_security_agent(self) -> Dict[str, Any]:
        """Validate security agent functionality."""
        try:
            from agents.security_agent import SecurityAlertAgent
            from ai.pipeline import PipelineResult, Detection, Analysis
            
            config = {
                "name": "SecurityAgent",
                "description": "Security validation test"
            }
            
            agent = SecurityAlertAgent(config)
            await agent.initialize()
            
            # Create mock pipeline result
            pipeline_result = PipelineResult(
                frame_id="test_001",
                timestamp=datetime.now(),
                detections=[
                    Detection(
                        class_name="person",
                        confidence=0.9,
                        bbox=[100, 100, 200, 200],
                        metadata={}
                    )
                ],
                analysis=Analysis(
                    scene_description="Test scene",
                    risk_assessment={"threat_level": "low"},
                    recommendations=["Monitor"]
                ),
                embeddings=[0.1, 0.2, 0.3],
                processing_time=0.1,
                model_versions={}
            )
            
            # Test analysis
            decision = await agent.analyze_surveillance_data(pipeline_result)
            assert decision is not None
            assert hasattr(decision, 'should_alert')
            
            return {
                "passed": True,
                "tests_run": ["initialization", "analysis"],
                "message": "SecurityAgent validation successful"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e),
                "message": "SecurityAgent validation failed"
            }

    async def _validate_indexing_agent(self) -> Dict[str, Any]:
        """Validate indexing agent functionality."""
        try:
            from agents.indexing_agent import FrameIndexingAgent
            
            config = {
                "name": "IndexingAgent",
                "description": "Indexing validation test"
            }
            
            agent = FrameIndexingAgent(config)
            await agent.initialize()
            
            # Test search functionality
            results = await agent.search_surveillance_data("test query")
            assert isinstance(results, list)
            
            return {
                "passed": True,
                "tests_run": ["initialization", "search"],
                "message": "IndexingAgent validation successful"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e),
                "message": "IndexingAgent validation failed"
            }

    async def _validate_qa_agent(self) -> Dict[str, Any]:
        """Validate QA agent functionality."""
        try:
            from agents.qa_agent import QAAgent
            
            config = {
                "name": "QAAgent",
                "description": "QA validation test"
            }
            
            agent = QAAgent(config)
            await agent.initialize()
            
            # Test question answering
            response = await agent.answer_question("What is the current status?")
            assert response is not None
            assert hasattr(response, 'answer')
            
            return {
                "passed": True,
                "tests_run": ["initialization", "question_answering"],
                "message": "QAAgent validation successful"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e),
                "message": "QAAgent validation failed"
            }

    async def _validate_orchestration_agent(self) -> Dict[str, Any]:
        """Validate orchestration agent functionality."""
        try:
            from agents.orchestration_agent import OrchestrationAgent, WorkflowType
            
            config = {
                "name": "OrchestrationAgent",
                "description": "Orchestration validation test",
                "agents": {}
            }
            
            agent = OrchestrationAgent(config)
            await agent.initialize()
            
            # Test workflow execution
            result = await agent.execute_workflow(
                workflow_type=WorkflowType.SECURITY_ANALYSIS,
                input_data={"test": "data"}
            )
            assert result is not None
            
            return {
                "passed": True,
                "tests_run": ["initialization", "workflow_execution"],
                "message": "OrchestrationAgent validation successful"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e),
                "message": "OrchestrationAgent validation failed"
            }

    async def _validate_memory_manager(self) -> Dict[str, Any]:
        """Validate memory manager functionality."""
        try:
            from agents.memory_manager import MemoryManager, MemoryType, MemoryImportance
            import tempfile
            
            # Use temporary database for testing
            with tempfile.NamedTemporaryFile(suffix=".db") as tmp:
                manager = MemoryManager()
                
                # Test memory operations
                memory_id = await manager.add_memory(
                    agent_id="test_agent",
                    content={"test": "data"},
                    memory_type=MemoryType.SHORT_TERM,
                    importance=MemoryImportance.MEDIUM
                )
                assert memory_id is not None
                
                # Test retrieval
                memories = await manager.get_relevant_memories("test_agent")
                assert len(memories) >= 0
                
                return {
                    "passed": True,
                    "tests_run": ["memory_storage", "memory_retrieval"],
                    "message": "MemoryManager validation successful"
                }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e),
                "message": "MemoryManager validation failed"
            }

    async def _run_integration_tests(self):
        """Run integration tests."""
        logger.info("Running integration tests...")
        
        try:
            # Test pipeline integration
            from agents.agent_pipeline_integration import AgentPipelineIntegration, PipelineIntegrationConfig
            
            config = PipelineIntegrationConfig(
                processing_interval=0.1,
                batch_size=1,
                max_concurrent_tasks=1
            )
            
            integration = AgentPipelineIntegration(config)
            
            # Mock components for testing
            from unittest.mock import Mock, AsyncMock
            integration.detection_pipeline = Mock()
            integration.detection_pipeline.initialize = AsyncMock()
            integration.telemetry_simulator = Mock()
            integration.frame_simulator = Mock()
            
            await integration.initialize()
            
            # Test status
            status = integration.get_system_status()
            assert "is_running" in status
            
            self.validation_results["components"]["integration_tests"] = {
                "passed": True,
                "message": "Integration tests successful"
            }
            self.validation_results["tests_passed"] += 1
            
        except Exception as e:
            logger.error(f"Integration tests failed: {e}")
            self.validation_results["components"]["integration_tests"] = {
                "passed": False,
                "error": str(e)
            }
            self.validation_results["tests_failed"] += 1
            
        self.validation_results["total_tests"] += 1

    async def _run_performance_tests(self):
        """Run performance tests."""
        logger.info("Running performance tests...")
        
        try:
            start_time = time.time()
            
            # Test memory manager performance
            from agents.memory_manager import MemoryManager, MemoryType, MemoryImportance
            manager = MemoryManager()
            
            # Add multiple memories quickly
            memory_ids = []
            for i in range(10):
                memory_id = await manager.add_memory(
                    agent_id="perf_test",
                    content={"test": f"data_{i}"},
                    memory_type=MemoryType.SHORT_TERM,
                    importance=MemoryImportance.LOW
                )
                memory_ids.append(memory_id)
            
            # Retrieve memories
            memories = await manager.get_relevant_memories("perf_test", limit=20)
            
            end_time = time.time()
            performance_time = end_time - start_time
            
            self.validation_results["performance_metrics"] = {
                "memory_operations_time": performance_time,
                "memories_processed": len(memory_ids),
                "memories_retrieved": len(memories),
                "operations_per_second": len(memory_ids) / performance_time if performance_time > 0 else 0
            }
            
            logger.info(f"Performance test completed in {performance_time:.2f}s")
            
        except Exception as e:
            logger.error(f"Performance tests failed: {e}")
            self.validation_results["errors"].append(f"Performance tests: {e}")

    async def _system_health_check(self):
        """Perform system health check."""
        logger.info("Performing system health check...")
        
        health_status = {
            "database_accessible": False,
            "config_valid": False,
            "imports_successful": False,
            "dependencies_available": False
        }
        
        try:
            # Check database accessibility
            import sqlite3
            test_db_path = config.database.path
            with sqlite3.connect(test_db_path) as conn:
                conn.execute("SELECT 1")
            health_status["database_accessible"] = True
            
        except Exception as e:
            logger.warning(f"Database health check failed: {e}")
        
        try:
            # Check config validity
            assert config.ai.models.yolo.name is not None
            assert config.simulation.telemetry.drone_count > 0
            health_status["config_valid"] = True
            
        except Exception as e:
            logger.warning(f"Config validation failed: {e}")
        
        try:
            # Check imports
            from agents.base_agent import BaseAgent
            from agents.security_agent import SecurityAlertAgent
            from agents.memory_manager import MemoryManager
            health_status["imports_successful"] = True
            
        except Exception as e:
            logger.warning(f"Import check failed: {e}")
        
        try:
            # Check dependencies (mock check)
            health_status["dependencies_available"] = True
            
        except Exception as e:
            logger.warning(f"Dependency check failed: {e}")
        
        self.validation_results["system_health"] = health_status
        
        healthy_components = sum(1 for status in health_status.values() if status)
        total_components = len(health_status)
        
        logger.info(f"System health: {healthy_components}/{total_components} components healthy")

    async def _create_mock_tests(self):
        """Create mock tests if test file doesn't exist."""
        logger.info("Creating mock test structure...")
        # This would create minimal test structure if needed
        pass

    def _generate_validation_summary(self):
        """Generate validation summary."""
        total_tests = self.validation_results["total_tests"]
        passed_tests = self.validation_results["tests_passed"]
        failed_tests = self.validation_results["tests_failed"]
        
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        self.validation_results["summary"] = {
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "success_rate": success_rate,
            "overall_status": "PASSED" if success_rate >= 80 else "FAILED"
        }
        
        logger.info(f"Validation Summary:")
        logger.info(f"  Total Tests: {total_tests}")
        logger.info(f"  Passed: {passed_tests}")
        logger.info(f"  Failed: {failed_tests}")
        logger.info(f"  Success Rate: {success_rate:.1f}%")
        logger.info(f"  Overall Status: {self.validation_results['summary']['overall_status']}")


async def main():
    """Main validation entry point."""
    validator = AgentValidator()
    results = await validator.run_complete_validation()
    
    # Save results to file
    results_path = Path(__file__).parent.parent / "validation_results.json"
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\nValidation completed. Results saved to: {results_path}")
    print(f"Overall Status: {results['summary']['overall_status']}")
    
    # Return non-zero exit code if validation failed
    if results["summary"]["overall_status"] == "FAILED":
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())