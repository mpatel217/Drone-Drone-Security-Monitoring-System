"""
LangChain Agents Pipeline Integration

This module integrates the LangChain agents with the AI pipeline and simulation system,
providing seamless communication between data simulation, AI processing, and agent reasoning.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union, Callable
from dataclasses import dataclass
from pathlib import Path
import uuid

from ..ai.pipeline import DetectionPipeline
from ..simulation.telemetry_simulation import TelemetrySimulator
from ..simulation.frame_simulation import FrameSimulator
from ..utils.logger import setup_logger
from ..config.config import get_config

# Import agents
from .security_agent import SecurityAlertAgent
from .indexing_agent import FrameIndexingAgent
from .qa_agent import QAAgent
from .orchestration_agent import OrchestrationAgent
from .memory_manager import MemoryManager, MemoryType, MemoryImportance

logger = setup_logger(__name__)
config = get_config()


@dataclass
class PipelineIntegrationConfig:
    """Configuration for pipeline integration."""
    processing_interval: float = 1.0  # seconds
    batch_size: int = 10
    max_concurrent_tasks: int = 5
    enable_real_time_alerts: bool = True
    enable_frame_indexing: bool = True
    memory_retention_hours: int = 24
    alert_cooldown_seconds: int = 30


@dataclass
class ProcessingResult:
    """Result from integrated pipeline processing."""
    timestamp: datetime
    telemetry_data: Dict[str, Any]
    frame_data: Dict[str, Any]
    pipeline_result: Dict[str, Any]
    agent_responses: Dict[str, Any]
    alerts_generated: List[Dict[str, Any]]
    processing_time: float
    success: bool
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class AgentPipelineIntegration:
    """Main integration system connecting agents with AI pipeline."""

    def __init__(
        self,
        config_override: Optional[PipelineIntegrationConfig] = None
    ):
        self.config = config_override or PipelineIntegrationConfig()
        
        # Initialize core systems
        self.detection_pipeline = DetectionPipeline()
        self.telemetry_simulator = TelemetrySimulator()
        self.frame_simulator = FrameSimulator()
        self.memory_manager = MemoryManager()
        
        # Initialize agents
        self.security_agent = None
        self.indexing_agent = None
        self.qa_agent = None
        self.orchestration_agent = None
        
        # State tracking
        self.is_running = False
        self.last_alert_time: Dict[str, datetime] = {}
        self.processing_stats = {
            "total_processed": 0,
            "successful_processes": 0,
            "alerts_generated": 0,
            "frames_indexed": 0,
            "average_processing_time": 0.0
        }
        
        logger.info("Initialized agent pipeline integration")

    async def initialize(self):
        """Initialize all agents and systems."""
        try:
            # Initialize detection pipeline
            await self.detection_pipeline.initialize()
            
            # Initialize agents with memory management
            self.security_agent = SecurityAlertAgent({
                "name": "SecurityAgent",
                "description": "Security threat analysis and alerting",
                "memory_manager": self.memory_manager
            })
            
            self.indexing_agent = FrameIndexingAgent({
                "name": "IndexingAgent", 
                "description": "Frame indexing and search",
                "memory_manager": self.memory_manager
            })
            
            self.qa_agent = QAAgent({
                "name": "QAAgent",
                "description": "Question answering and reporting",
                "memory_manager": self.memory_manager
            })
            
            self.orchestration_agent = OrchestrationAgent({
                "name": "OrchestrationAgent",
                "description": "Multi-agent coordination",
                "memory_manager": self.memory_manager,
                "agents": {
                    "security": self.security_agent,
                    "indexing": self.indexing_agent,
                    "qa": self.qa_agent
                }
            })
            
            # Initialize all agents
            await asyncio.gather(
                self.security_agent.initialize(),
                self.indexing_agent.initialize(),
                self.qa_agent.initialize(),
                self.orchestration_agent.initialize()
            )
            
            logger.info("Successfully initialized all agents and pipeline integration")
            
        except Exception as e:
            logger.error(f"Failed to initialize pipeline integration: {e}")
            raise

    async def start_processing(self) -> None:
        """Start the integrated processing loop."""
        if self.is_running:
            logger.warning("Processing already running")
            return
            
        try:
            self.is_running = True
            logger.info("Starting integrated agent pipeline processing")
            
            # Start conversation context for all agents
            conversation_contexts = {}
            for agent_name, agent in [
                ("security", self.security_agent),
                ("indexing", self.indexing_agent), 
                ("qa", self.qa_agent),
                ("orchestration", self.orchestration_agent)
            ]:
                if agent:
                    context = await self.memory_manager.conversation_manager.start_conversation(
                        agent_id=agent.config["name"],
                        user_id="system"
                    )
                    conversation_contexts[agent_name] = context.conversation_id
            
            # Main processing loop
            while self.is_running:
                try:
                    # Process a batch of data
                    results = await self._process_batch(conversation_contexts)
                    
                    # Update statistics
                    self._update_stats(results)
                    
                    # Wait for next interval
                    await asyncio.sleep(self.config.processing_interval)
                    
                except Exception as e:
                    logger.error(f"Error in processing loop: {e}")
                    await asyncio.sleep(self.config.processing_interval * 2)
            
            # End conversations
            for conv_id in conversation_contexts.values():
                await self.memory_manager.conversation_manager.end_conversation(conv_id)
                
        except Exception as e:
            logger.error(f"Failed to start processing: {e}")
            raise
        finally:
            self.is_running = False

    async def stop_processing(self) -> None:
        """Stop the processing loop."""
        logger.info("Stopping integrated pipeline processing")
        self.is_running = False

    async def _process_batch(self, conversation_contexts: Dict[str, str]) -> List[ProcessingResult]:
        """Process a batch of simulated data through the pipeline."""
        try:
            start_time = datetime.now()
            results = []
            
            # Generate batch of simulated data
            telemetry_batch = await self._generate_telemetry_batch()
            frame_batch = await self._generate_frame_batch()
            
            # Process each data point
            semaphore = asyncio.Semaphore(self.config.max_concurrent_tasks)
            
            async def process_single_item(telemetry_data, frame_data):
                async with semaphore:
                    return await self._process_single_datapoint(
                        telemetry_data, frame_data, conversation_contexts
                    )
            
            # Process all items concurrently
            tasks = [
                process_single_item(telemetry_batch[i], frame_batch[i])
                for i in range(min(len(telemetry_batch), len(frame_batch)))
            ]
            
            if tasks:
                results = await asyncio.gather(*tasks, return_exceptions=True)
                # Filter out exceptions
                results = [r for r in results if isinstance(r, ProcessingResult)]
            
            processing_time = (datetime.now() - start_time).total_seconds()
            logger.debug(f"Processed batch of {len(results)} items in {processing_time:.2f}s")
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to process batch: {e}")
            return []

    async def _process_single_datapoint(
        self,
        telemetry_data: Dict[str, Any],
        frame_data: Dict[str, Any],
        conversation_contexts: Dict[str, str]
    ) -> ProcessingResult:
        """Process a single datapoint through the complete pipeline."""
        start_time = datetime.now()
        errors = []
        
        try:
            # Run AI pipeline on frame data
            pipeline_result = await self.detection_pipeline.process_frame(
                frame_path=frame_data.get("frame_path", ""),
                metadata={"telemetry": telemetry_data}
            )
            
            agent_responses = {}
            alerts_generated = []
            
            # Security analysis
            if self.security_agent and self.config.enable_real_time_alerts:
                try:
                    # Add context to memory
                    await self.memory_manager.add_memory(
                        agent_id=self.security_agent.config["name"],
                        content={
                            "type": "surveillance_data",
                            "telemetry": telemetry_data,
                            "frame_data": frame_data,
                            "pipeline_result": pipeline_result.dict()
                        },
                        memory_type=MemoryType.WORKING,
                        importance=MemoryImportance.MEDIUM,
                        conversation_id=conversation_contexts.get("security")
                    )
                    
                    # Analyze for security threats
                    alert_decision = await self.security_agent.analyze_surveillance_data(
                        pipeline_result=pipeline_result
                    )
                    
                    agent_responses["security"] = alert_decision.dict()
                    
                    # Generate alert if needed (with cooldown)
                    if (alert_decision.should_alert and 
                        self._check_alert_cooldown(alert_decision.alert_type)):
                        
                        alert = await self._generate_alert(
                            alert_decision, telemetry_data, frame_data, pipeline_result
                        )
                        alerts_generated.append(alert)
                        self.last_alert_time[alert_decision.alert_type] = datetime.now()
                        
                except Exception as e:
                    errors.append(f"Security analysis failed: {e}")
                    logger.error(f"Security analysis failed: {e}")
            
            # Frame indexing
            if self.indexing_agent and self.config.enable_frame_indexing:
                try:
                    # Index the frame data
                    index_result = await self.indexing_agent.index_surveillance_frame(
                        frame_data=frame_data,
                        pipeline_result=pipeline_result,
                        telemetry_data=telemetry_data
                    )
                    
                    agent_responses["indexing"] = index_result.dict()
                    
                    # Add to memory
                    await self.memory_manager.add_memory(
                        agent_id=self.indexing_agent.config["name"],
                        content={
                            "type": "indexed_frame",
                            "index_result": index_result.dict(),
                            "metadata": {
                                "frame_path": frame_data.get("frame_path"),
                                "timestamp": telemetry_data.get("timestamp")
                            }
                        },
                        memory_type=MemoryType.LONG_TERM,
                        importance=MemoryImportance.MEDIUM,
                        conversation_id=conversation_contexts.get("indexing")
                    )
                    
                except Exception as e:
                    errors.append(f"Frame indexing failed: {e}")
                    logger.error(f"Frame indexing failed: {e}")
            
            # Update QA agent with current data
            if self.qa_agent:
                try:
                    await self.memory_manager.add_memory(
                        agent_id=self.qa_agent.config["name"],
                        content={
                            "type": "processed_data",
                            "telemetry": telemetry_data,
                            "detections": pipeline_result.detections,
                            "analysis": pipeline_result.analysis,
                            "timestamp": telemetry_data.get("timestamp", datetime.now().isoformat())
                        },
                        memory_type=MemoryType.LONG_TERM,
                        importance=MemoryImportance.LOW,
                        conversation_id=conversation_contexts.get("qa")
                    )
                except Exception as e:
                    errors.append(f"QA memory update failed: {e}")
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            return ProcessingResult(
                timestamp=datetime.now(),
                telemetry_data=telemetry_data,
                frame_data=frame_data,
                pipeline_result=pipeline_result.dict(),
                agent_responses=agent_responses,
                alerts_generated=alerts_generated,
                processing_time=processing_time,
                success=len(errors) == 0,
                errors=errors
            )
            
        except Exception as e:
            processing_time = (datetime.now() - start_time).total_seconds()
            logger.error(f"Failed to process datapoint: {e}")
            
            return ProcessingResult(
                timestamp=datetime.now(),
                telemetry_data=telemetry_data,
                frame_data=frame_data,
                pipeline_result={},
                agent_responses={},
                alerts_generated=[],
                processing_time=processing_time,
                success=False,
                errors=[str(e)]
            )

    async def _generate_telemetry_batch(self) -> List[Dict[str, Any]]:
        """Generate a batch of simulated telemetry data."""
        try:
            batch = []
            for _ in range(self.config.batch_size):
                telemetry = await self.telemetry_simulator.generate_telemetry_point()
                batch.append(telemetry.dict())
            return batch
        except Exception as e:
            logger.error(f"Failed to generate telemetry batch: {e}")
            return []

    async def _generate_frame_batch(self) -> List[Dict[str, Any]]:
        """Generate a batch of simulated frame data."""
        try:
            batch = []
            for _ in range(self.config.batch_size):
                frame = await self.frame_simulator.generate_frame()
                batch.append({
                    "frame_id": frame.frame_id,
                    "frame_path": frame.output_path,
                    "timestamp": frame.timestamp.isoformat(),
                    "metadata": frame.metadata
                })
            return batch
        except Exception as e:
            logger.error(f"Failed to generate frame batch: {e}")
            return []

    def _check_alert_cooldown(self, alert_type: str) -> bool:
        """Check if alert cooldown period has passed."""
        if alert_type not in self.last_alert_time:
            return True
        
        time_since_last = datetime.now() - self.last_alert_time[alert_type]
        return time_since_last.total_seconds() >= self.config.alert_cooldown_seconds

    async def _generate_alert(
        self,
        alert_decision: Any,
        telemetry_data: Dict[str, Any],
        frame_data: Dict[str, Any],
        pipeline_result: Any
    ) -> Dict[str, Any]:
        """Generate a structured alert."""
        return {
            "alert_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "alert_type": alert_decision.alert_type,
            "severity": alert_decision.severity,
            "message": alert_decision.message,
            "evidence": alert_decision.evidence,
            "recommendations": alert_decision.recommendations,
            "confidence": alert_decision.confidence,
            "context": {
                "telemetry": telemetry_data,
                "frame_info": {
                    "frame_id": frame_data.get("frame_id"),
                    "timestamp": frame_data.get("timestamp")
                },
                "detections": len(pipeline_result.detections) if hasattr(pipeline_result, 'detections') else 0
            }
        }

    def _update_stats(self, results: List[ProcessingResult]) -> None:
        """Update processing statistics."""
        if not results:
            return
        
        total_results = len(results)
        successful_results = len([r for r in results if r.success])
        total_alerts = sum(len(r.alerts_generated) for r in results)
        avg_time = sum(r.processing_time for r in results) / total_results if total_results > 0 else 0
        
        self.processing_stats["total_processed"] += total_results
        self.processing_stats["successful_processes"] += successful_results
        self.processing_stats["alerts_generated"] += total_alerts
        
        # Update running average
        prev_avg = self.processing_stats["average_processing_time"]
        total_processed = self.processing_stats["total_processed"]
        self.processing_stats["average_processing_time"] = (
            (prev_avg * (total_processed - total_results) + avg_time * total_results) / total_processed
            if total_processed > 0 else 0
        )

    async def query_system(self, query: str, agent_type: str = "qa") -> Dict[str, Any]:
        """Query the system through specified agent."""
        try:
            if agent_type == "qa" and self.qa_agent:
                response = await self.qa_agent.answer_question(query)
                return response.dict()
            elif agent_type == "security" and self.security_agent:
                # Get recent surveillance context
                recent_memories = await self.memory_manager.get_relevant_memories(
                    agent_id=self.security_agent.config["name"],
                    query=query,
                    limit=10
                )
                context = {"recent_events": [m.content for m in recent_memories]}
                response = await self.security_agent.analyze_query(query, context)
                return response
            elif agent_type == "indexing" and self.indexing_agent:
                response = await self.indexing_agent.search_surveillance_data(query)
                return {"results": [r.dict() for r in response]}
            elif agent_type == "orchestration" and self.orchestration_agent:
                response = await self.orchestration_agent.execute_workflow(
                    workflow_type="SECURITY_ANALYSIS",
                    input_data={"query": query}
                )
                return response.dict()
            else:
                return {"error": f"Unknown agent type: {agent_type}"}
                
        except Exception as e:
            logger.error(f"Failed to query system: {e}")
            return {"error": str(e)}

    async def generate_report(
        self,
        report_type: str = "security_summary",
        time_period_hours: int = 24
    ) -> Dict[str, Any]:
        """Generate comprehensive report using QA agent."""
        try:
            if not self.qa_agent:
                return {"error": "QA agent not available"}
            
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=time_period_hours)
            
            # Map report types
            report_type_mapping = {
                "security_summary": "SECURITY_SUMMARY",
                "incident_report": "INCIDENT_REPORT", 
                "performance_report": "PERFORMANCE_ANALYSIS",
                "comprehensive": "COMPREHENSIVE_ANALYSIS"
            }
            
            mapped_type = report_type_mapping.get(report_type, "SECURITY_SUMMARY")
            
            report = await self.qa_agent.generate_security_report(
                report_type=mapped_type,
                time_period=(start_time, end_time)
            )
            
            return report.dict()
            
        except Exception as e:
            logger.error(f"Failed to generate report: {e}")
            return {"error": str(e)}

    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status and statistics."""
        return {
            "is_running": self.is_running,
            "agents_initialized": {
                "security": self.security_agent is not None,
                "indexing": self.indexing_agent is not None,
                "qa": self.qa_agent is not None,
                "orchestration": self.orchestration_agent is not None
            },
            "processing_stats": self.processing_stats.copy(),
            "last_alert_times": {
                alert_type: time.isoformat() 
                for alert_type, time in self.last_alert_time.items()
            },
            "config": {
                "processing_interval": self.config.processing_interval,
                "batch_size": self.config.batch_size,
                "max_concurrent_tasks": self.config.max_concurrent_tasks,
                "real_time_alerts": self.config.enable_real_time_alerts,
                "frame_indexing": self.config.enable_frame_indexing
            }
        }


# Factory function for easy instantiation
def create_agent_pipeline_integration(
    config: Optional[PipelineIntegrationConfig] = None
) -> AgentPipelineIntegration:
    """Create an agent pipeline integration instance."""
    return AgentPipelineIntegration(config)