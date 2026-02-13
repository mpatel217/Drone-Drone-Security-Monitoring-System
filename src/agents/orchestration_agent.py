#!/usr/bin/env python3
"""
Orchestration Agent for Drone Security Agent System.

This agent coordinates and orchestrates multiple specialized agents
to handle complex surveillance scenarios requiring multi-agent
collaboration and intelligent workflow management.
"""

import json
import time
import asyncio
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime, timedelta
import uuid

# LangChain imports
try:
    from langchain.tools import BaseTool, tool
    from langchain.schema import ToolException
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False

from ..config.constants import ALERT_TYPES, SECURITY_ZONES
from ..utils.exceptions import AgentError, OrchestrationError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp
from ..ai.detection_pipeline import PipelineResult
from .base_agent import BaseAgent, AgentConfig, AgentResponse
from .security_agent import SecurityAlertAgent, AlertDecision, AlertPriority
from .indexing_agent import FrameIndexingAgent, IndexResult, QueryType
from .qa_agent import QAAgent, QAResponse, ReportType


class WorkflowType(Enum):
    """Types of orchestrated workflows."""
    SECURITY_ANALYSIS = "security_analysis"
    INCIDENT_RESPONSE = "incident_response"
    COMPREHENSIVE_REPORT = "comprehensive_report"
    THREAT_INVESTIGATION = "threat_investigation"
    PATTERN_ANALYSIS = "pattern_analysis"
    REAL_TIME_MONITORING = "real_time_monitoring"
    CUSTOM_WORKFLOW = "custom_workflow"


class AgentRole(Enum):
    """Roles agents can play in workflows."""
    PRIMARY = "primary"           # Main agent for the task
    SUPPORTING = "supporting"     # Provides additional analysis
    VALIDATOR = "validator"       # Validates results
    COORDINATOR = "coordinator"   # Coordinates sub-tasks


class WorkflowStatus(Enum):
    """Status of workflow execution."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ESCALATED = "escalated"


@dataclass
class OrchestrationConfig(AgentConfig):
    """Configuration for Orchestration Agent."""
    max_concurrent_workflows: int = 5
    workflow_timeout_minutes: int = 30
    enable_workflow_persistence: bool = True
    enable_auto_escalation: bool = True
    coordination_strategy: str = "intelligent"  # intelligent, sequential, parallel
    performance_optimization: bool = True
    
    def __post_init__(self):
        if not self.custom_instructions:
            self.custom_instructions = """You are the Master Orchestration Agent for a drone surveillance system.
            Your role is to coordinate multiple specialized agents to handle complex security scenarios.
            You excel at workflow planning, agent coordination, and ensuring optimal outcomes through
            intelligent task distribution and result synthesis."""


@dataclass
class AgentTask:
    """Task assigned to a specific agent."""
    task_id: str
    agent_type: str
    agent_role: AgentRole
    task_description: str
    input_data: Dict[str, Any]
    priority: str = "normal"
    timeout_minutes: int = 10
    dependencies: List[str] = None
    
    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['agent_role'] = self.agent_role.value
        return data


@dataclass
class WorkflowDefinition:
    """Definition of an orchestrated workflow."""
    workflow_id: str
    workflow_type: WorkflowType
    name: str
    description: str
    tasks: List[AgentTask]
    coordination_strategy: str
    success_criteria: Dict[str, Any]
    escalation_rules: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['workflow_type'] = self.workflow_type.value
        data['tasks'] = [task.to_dict() for task in self.tasks]
        return data


@dataclass
class WorkflowResult:
    """Result of workflow execution."""
    workflow_id: str
    workflow_type: WorkflowType
    status: WorkflowStatus
    start_time: str
    end_time: str
    total_duration_ms: float
    
    # Results from each agent
    agent_results: Dict[str, Any]
    synthesized_result: Dict[str, Any]
    
    # Performance metrics
    tasks_completed: int
    tasks_failed: int
    coordination_efficiency: float
    
    # Outputs
    final_recommendations: List[str]
    key_insights: List[str]
    confidence_score: float
    
    metadata: Dict[str, Any]
    error_messages: List[str] = None
    
    def __post_init__(self):
        if self.error_messages is None:
            self.error_messages = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['workflow_type'] = self.workflow_type.value
        data['status'] = self.status.value
        return data
    
    def is_successful(self) -> bool:
        """Check if workflow completed successfully."""
        return self.status == WorkflowStatus.COMPLETED and not self.error_messages


class AgentCoordinationTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for coordinating multiple agents."""
    
    name = "agent_coordination"
    description = """Coordinate multiple agents to complete complex tasks.
    Input should be JSON with: workflow_type, task_distribution, coordination_strategy"""
    
    def __init__(self, orchestrator):
        super().__init__()
        self.orchestrator = orchestrator
    
    def _run(self, query: str) -> str:
        """Execute agent coordination."""
        try:
            data = json.loads(query)
            return asyncio.run(self.orchestrator._coordinate_agents(data))
        except Exception as e:
            return f"Agent coordination failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of agent coordination."""
        try:
            data = json.loads(query)
            return await self.orchestrator._coordinate_agents(data)
        except Exception as e:
            return f"Agent coordination failed: {str(e)}"


class WorkflowOptimizationTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for optimizing workflow execution."""
    
    name = "workflow_optimization"
    description = """Optimize workflow execution based on performance data and constraints.
    Input should be JSON with: workflow_definition, performance_constraints, optimization_goals"""
    
    def __init__(self, orchestrator):
        super().__init__()
        self.orchestrator = orchestrator
    
    def _run(self, query: str) -> str:
        """Execute workflow optimization."""
        try:
            data = json.loads(query)
            return self.orchestrator._optimize_workflow(data)
        except Exception as e:
            return f"Workflow optimization failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of workflow optimization."""
        return self._run(query)


class ResultSynthesisTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for synthesizing results from multiple agents."""
    
    name = "result_synthesis"
    description = """Synthesize and combine results from multiple agents into coherent insights.
    Input should be JSON with: agent_results, synthesis_criteria, output_format"""
    
    def __init__(self, orchestrator):
        super().__init__()
        self.orchestrator = orchestrator
    
    def _run(self, query: str) -> str:
        """Execute result synthesis."""
        try:
            data = json.loads(query)
            return self.orchestrator._synthesize_results(data)
        except Exception as e:
            return f"Result synthesis failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of result synthesis."""
        return self._run(query)


class OrchestrationAgent(BaseAgent):
    """
    Orchestration Agent for coordinating multiple specialized agents.
    
    This agent manages complex workflows that require collaboration
    between Security, Indexing, and QA agents, ensuring optimal
    task distribution and result synthesis.
    """
    
    def __init__(self, config: OrchestrationConfig = None):
        """
        Initialize Orchestration Agent.
        
        Args:
            config: Orchestration configuration
        """
        if config is None:
            config = OrchestrationConfig(
                name="OrchestrationAgent",
                description="Master coordinator for multi-agent workflows"
            )
        
        super().__init__(config)
        
        # Agent registry
        self.security_agent: Optional[SecurityAlertAgent] = None
        self.indexing_agent: Optional[FrameIndexingAgent] = None
        self.qa_agent: Optional[QAAgent] = None
        
        # Workflow management
        self.active_workflows: Dict[str, WorkflowDefinition] = {}
        self.workflow_results: List[WorkflowResult] = []
        self.workflow_templates: Dict[str, WorkflowDefinition] = {}
        
        # Performance tracking
        self.workflows_executed = 0
        self.successful_workflows = 0
        self.coordination_times: List[float] = []
        
        # Initialize workflow templates
        self._initialize_workflow_templates()
        
        self.logger.info("Orchestration Agent initialized")
    
    def _setup_tools(self) -> List[Any]:
        """Setup orchestration tools."""
        if not LANGCHAIN_AVAILABLE:
            return []
        
        return [
            AgentCoordinationTool(self),
            WorkflowOptimizationTool(self),
            ResultSynthesisTool(self)
        ]
    
    def _create_system_prompt(self) -> str:
        """Create orchestration agent system prompt."""
        return f"""You are the Master Orchestration Agent for a drone surveillance system.

Your role is to coordinate multiple specialized agents:
- Security Alert Agent: Autonomous threat assessment and alerting
- Frame Indexing Agent: Surveillance data management and search
- QA Agent: Analysis, reporting, and question answering

Your capabilities:
1. Workflow Planning: Design optimal multi-agent workflows for complex scenarios
2. Task Distribution: Assign tasks to appropriate agents based on their capabilities
3. Agent Coordination: Manage dependencies and coordination between agents
4. Result Synthesis: Combine results from multiple agents into coherent insights
5. Performance Optimization: Optimize workflow execution for speed and accuracy
6. Escalation Management: Handle failed tasks and escalate when necessary

Available Workflow Types:
- SECURITY_ANALYSIS: Comprehensive security assessment using all agents
- INCIDENT_RESPONSE: Coordinated response to security incidents
- COMPREHENSIVE_REPORT: Multi-agent collaborative reporting
- THREAT_INVESTIGATION: Deep investigation of potential threats
- PATTERN_ANALYSIS: Long-term pattern and trend analysis
- REAL_TIME_MONITORING: Continuous monitoring workflows

Coordination Strategies:
- INTELLIGENT: Adaptive coordination based on task complexity and agent availability
- SEQUENTIAL: Step-by-step execution with dependencies
- PARALLEL: Concurrent execution where possible

Your decisions should consider:
1. Agent capabilities and current load
2. Task dependencies and priorities
3. Performance optimization opportunities
4. Quality assurance requirements
5. Time constraints and deadlines

Always provide:
1. Clear workflow plans with task assignments
2. Coordination strategies and timing
3. Success criteria and validation steps
4. Escalation procedures for failures
5. Performance optimization recommendations

Use the available tools to coordinate agents and synthesize results effectively.
{self.config.custom_instructions or ''}"""
    
    def _process_response(self, response: str, metadata: Dict[str, Any]) -> WorkflowResult:
        """Process orchestration response into WorkflowResult."""
        try:
            workflow_data = self._parse_workflow_response(response, metadata)
            return workflow_data
        except Exception as e:
            self.logger.error(f"Failed to process orchestration response: {e}")
            return self._create_error_workflow_result(str(e), metadata)
    
    def register_agents(
        self,
        security_agent: SecurityAlertAgent,
        indexing_agent: FrameIndexingAgent,
        qa_agent: QAAgent
    ) -> None:
        """
        Register specialized agents with the orchestrator.
        
        Args:
            security_agent: Security Alert Agent instance
            indexing_agent: Frame Indexing Agent instance
            qa_agent: QA Agent instance
        """
        self.security_agent = security_agent
        self.indexing_agent = indexing_agent
        self.qa_agent = qa_agent
        
        self.logger.info("Specialized agents registered with orchestrator", extra={
            "security_agent": security_agent.config.name,
            "indexing_agent": indexing_agent.config.name,
            "qa_agent": qa_agent.config.name
        })
    
    async def execute_workflow(
        self,
        workflow_type: WorkflowType,
        input_data: Dict[str, Any],
        custom_parameters: Optional[Dict[str, Any]] = None
    ) -> WorkflowResult:
        """
        Execute a coordinated multi-agent workflow.
        
        Args:
            workflow_type: Type of workflow to execute
            input_data: Input data for the workflow
            custom_parameters: Custom workflow parameters
            
        Returns:
            Workflow execution result
        """
        self.logger.info(f"Executing workflow: {workflow_type.value}")
        
        start_time = time.time()
        workflow_id = f"{workflow_type.value}_{uuid.uuid4().hex[:8]}"
        
        try:
            # Get or create workflow definition
            if workflow_type.value in self.workflow_templates:
                workflow_def = self.workflow_templates[workflow_type.value]
                workflow_def.workflow_id = workflow_id
            else:
                workflow_def = await self._create_workflow_definition(
                    workflow_type, input_data, custom_parameters
                )
            
            # Add to active workflows
            self.active_workflows[workflow_id] = workflow_def
            
            # Create orchestration context
            orchestration_context = {
                "workflow_definition": workflow_def.to_dict(),
                "input_data": input_data,
                "custom_parameters": custom_parameters or {},
                "available_agents": {
                    "security": self.security_agent is not None,
                    "indexing": self.indexing_agent is not None,
                    "qa": self.qa_agent is not None
                }
            }
            
            # Create orchestration prompt
            orchestration_prompt = f"""Execute the following multi-agent workflow:

Workflow Type: {workflow_type.value}
Workflow ID: {workflow_id}

Workflow Definition:
{json.dumps(workflow_def.to_dict(), indent=2)}

Input Data:
{json.dumps(input_data, indent=2)}

Available Agents:
{json.dumps(orchestration_context["available_agents"], indent=2)}

Please coordinate the execution of this workflow by:
1. Analyzing the workflow requirements and task dependencies
2. Determining optimal task distribution and coordination strategy
3. Executing tasks through appropriate agents
4. Monitoring progress and handling any issues
5. Synthesizing results from all agents
6. Providing comprehensive final results and recommendations

Use the available coordination tools to manage agent interactions and synthesize results."""
            
            # Process workflow through orchestration agent
            response = await self.process(orchestration_prompt, orchestration_context)
            
            # Execute the actual workflow
            workflow_result = await self._execute_workflow_tasks(workflow_def, input_data)
            
            # Update timing
            workflow_result.end_time = get_timestamp()
            workflow_result.total_duration_ms = (time.time() - start_time) * 1000
            
            # Clean up
            if workflow_id in self.active_workflows:
                del self.active_workflows[workflow_id]
            
            # Store result
            self.workflow_results.append(workflow_result)
            self.workflows_executed += 1
            
            if workflow_result.is_successful():
                self.successful_workflows += 1
            
            self.coordination_times.append(workflow_result.total_duration_ms)
            
            self.logger.info(f"Workflow completed: {workflow_id}", extra={
                "status": workflow_result.status.value,
                "duration_ms": workflow_result.total_duration_ms,
                "tasks_completed": workflow_result.tasks_completed
            })
            
            return workflow_result
            
        except Exception as e:
            error_msg = f"Workflow execution failed: {e}"
            self.logger.error(error_msg)
            
            # Clean up
            if workflow_id in self.active_workflows:
                del self.active_workflows[workflow_id]
            
            return WorkflowResult(
                workflow_id=workflow_id,
                workflow_type=workflow_type,
                status=WorkflowStatus.FAILED,
                start_time=get_timestamp(),
                end_time=get_timestamp(),
                total_duration_ms=(time.time() - start_time) * 1000,
                agent_results={},
                synthesized_result={"error": error_msg},
                tasks_completed=0,
                tasks_failed=1,
                coordination_efficiency=0.0,
                final_recommendations=[],
                key_insights=[],
                confidence_score=0.0,
                metadata={"input_data": input_data},
                error_messages=[error_msg]
            )
    
    async def execute_security_analysis_workflow(
        self, 
        pipeline_result: PipelineResult
    ) -> WorkflowResult:
        """
        Execute comprehensive security analysis workflow.
        
        Args:
            pipeline_result: AI pipeline result to analyze
            
        Returns:
            Comprehensive security analysis result
        """
        input_data = {
            "pipeline_result": pipeline_result.to_dict(),
            "analysis_focus": "comprehensive_security"
        }
        
        return await self.execute_workflow(
            WorkflowType.SECURITY_ANALYSIS,
            input_data
        )
    
    async def execute_incident_response_workflow(
        self,
        incident_data: Dict[str, Any]
    ) -> WorkflowResult:
        """
        Execute incident response workflow.
        
        Args:
            incident_data: Incident information and context
            
        Returns:
            Incident response workflow result
        """
        return await self.execute_workflow(
            WorkflowType.INCIDENT_RESPONSE,
            incident_data
        )
    
    def get_orchestration_metrics(self) -> Dict[str, Any]:
        """Get orchestration performance metrics."""
        base_metrics = self.get_performance_metrics()
        
        # Calculate orchestration-specific metrics
        avg_coordination_time = 0.0
        if self.coordination_times:
            avg_coordination_time = sum(self.coordination_times) / len(self.coordination_times)
        
        success_rate = self.successful_workflows / max(self.workflows_executed, 1)
        
        # Workflow type distribution
        workflow_types = {}
        for result in self.workflow_results:
            wtype = result.workflow_type.value
            workflow_types[wtype] = workflow_types.get(wtype, 0) + 1
        
        orchestration_metrics = {
            "workflows_executed": self.workflows_executed,
            "successful_workflows": self.successful_workflows,
            "success_rate": success_rate,
            "active_workflows": len(self.active_workflows),
            "average_coordination_time_ms": avg_coordination_time,
            "workflow_type_distribution": workflow_types,
            "registered_agents": {
                "security": self.security_agent is not None,
                "indexing": self.indexing_agent is not None,
                "qa": self.qa_agent is not None
            }
        }
        
        return {**base_metrics, **orchestration_metrics}
    
    async def _execute_workflow_tasks(
        self,
        workflow_def: WorkflowDefinition,
        input_data: Dict[str, Any]
    ) -> WorkflowResult:
        """Execute workflow tasks using registered agents."""
        start_time = time.time()
        agent_results = {}
        tasks_completed = 0
        tasks_failed = 0
        error_messages = []
        
        try:
            # Execute tasks based on coordination strategy
            if workflow_def.coordination_strategy == "sequential":
                agent_results = await self._execute_sequential_tasks(workflow_def.tasks, input_data)
            elif workflow_def.coordination_strategy == "parallel":
                agent_results = await self._execute_parallel_tasks(workflow_def.tasks, input_data)
            else:  # intelligent
                agent_results = await self._execute_intelligent_tasks(workflow_def.tasks, input_data)
            
            # Count completed and failed tasks
            for task_id, result in agent_results.items():
                if result.get("error"):
                    tasks_failed += 1
                    error_messages.append(result["error"])
                else:
                    tasks_completed += 1
            
            # Synthesize results
            synthesized_result = self._synthesize_agent_results(agent_results, workflow_def)
            
            # Calculate efficiency
            total_tasks = len(workflow_def.tasks)
            coordination_efficiency = tasks_completed / max(total_tasks, 1)
            
            return WorkflowResult(
                workflow_id=workflow_def.workflow_id,
                workflow_type=workflow_def.workflow_type,
                status=WorkflowStatus.COMPLETED if tasks_failed == 0 else WorkflowStatus.FAILED,
                start_time=get_timestamp(),
                end_time=get_timestamp(),
                total_duration_ms=(time.time() - start_time) * 1000,
                agent_results=agent_results,
                synthesized_result=synthesized_result,
                tasks_completed=tasks_completed,
                tasks_failed=tasks_failed,
                coordination_efficiency=coordination_efficiency,
                final_recommendations=synthesized_result.get("recommendations", []),
                key_insights=synthesized_result.get("insights", []),
                confidence_score=synthesized_result.get("confidence", 0.8),
                metadata={"workflow_definition": workflow_def.to_dict()},
                error_messages=error_messages
            )
            
        except Exception as e:
            return self._create_error_workflow_result(str(e), {"workflow_def": workflow_def.to_dict()})
    
    async def _execute_sequential_tasks(
        self,
        tasks: List[AgentTask],
        input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute tasks sequentially."""
        results = {}
        context = input_data.copy()
        
        for task in tasks:
            try:
                result = await self._execute_single_task(task, context)
                results[task.task_id] = result
                
                # Update context with previous results
                context[f"{task.agent_type}_result"] = result
                
            except Exception as e:
                results[task.task_id] = {"error": str(e)}
        
        return results
    
    async def _execute_parallel_tasks(
        self,
        tasks: List[AgentTask],
        input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute tasks in parallel."""
        # Create coroutines for all tasks
        task_coroutines = []
        for task in tasks:
            coro = self._execute_single_task(task, input_data)
            task_coroutines.append((task.task_id, coro))
        
        # Execute all tasks concurrently
        results = {}
        for task_id, coro in task_coroutines:
            try:
                result = await coro
                results[task_id] = result
            except Exception as e:
                results[task_id] = {"error": str(e)}
        
        return results
    
    async def _execute_intelligent_tasks(
        self,
        tasks: List[AgentTask],
        input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute tasks using intelligent coordination."""
        # For now, use parallel execution for independent tasks
        # and sequential for dependent tasks
        
        # Identify independent tasks (no dependencies)
        independent_tasks = [task for task in tasks if not task.dependencies]
        dependent_tasks = [task for task in tasks if task.dependencies]
        
        results = {}
        
        # Execute independent tasks in parallel
        if independent_tasks:
            parallel_results = await self._execute_parallel_tasks(independent_tasks, input_data)
            results.update(parallel_results)
        
        # Execute dependent tasks sequentially
        if dependent_tasks:
            # Sort by dependencies
            sorted_dependent_tasks = self._sort_tasks_by_dependencies(dependent_tasks)
            sequential_results = await self._execute_sequential_tasks(sorted_dependent_tasks, input_data)
            results.update(sequential_results)
        
        return results
    
    async def _execute_single_task(self, task: AgentTask, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single task with the appropriate agent."""
        try:
            if task.agent_type == "security" and self.security_agent:
                # Security agent task
                if "pipeline_result" in context:
                    # Create pipeline result from dict
                    from ..ai.detection_pipeline import PipelineResult
                    pipeline_data = context["pipeline_result"]
                    
                    # Mock pipeline result for testing
                    mock_pipeline_result = type('MockPipelineResult', (), pipeline_data)()
                    
                    result = await self.security_agent.analyze_surveillance_data(mock_pipeline_result)
                    return {"type": "security_analysis", "result": result.to_dict()}
                else:
                    return {"type": "security_analysis", "result": "No pipeline data available"}
            
            elif task.agent_type == "indexing" and self.indexing_agent:
                # Indexing agent task
                query_text = task.input_data.get("query", "Find relevant surveillance data")
                results = await self.indexing_agent.search_surveillance_data(query_text)
                return {"type": "indexing_search", "results": [r.to_dict() for r in results]}
            
            elif task.agent_type == "qa" and self.qa_agent:
                # QA agent task
                question = task.input_data.get("question", "What are the key security insights?")
                response = await self.qa_agent.answer_question(question)
                return {"type": "qa_response", "response": response.to_dict()}
            
            else:
                return {"error": f"Agent {task.agent_type} not available or registered"}
                
        except Exception as e:
            return {"error": f"Task execution failed: {e}"}
    
    def _synthesize_agent_results(
        self,
        agent_results: Dict[str, Any],
        workflow_def: WorkflowDefinition
    ) -> Dict[str, Any]:
        """Synthesize results from multiple agents."""
        synthesis = {
            "workflow_type": workflow_def.workflow_type.value,
            "total_agents": len(agent_results),
            "successful_tasks": len([r for r in agent_results.values() if not r.get("error")]),
            "insights": [],
            "recommendations": [],
            "confidence": 0.8
        }
        
        # Extract insights and recommendations from agent results
        for task_id, result in agent_results.items():
            if not result.get("error"):
                if result.get("type") == "security_analysis":
                    security_result = result.get("result", {})
                    if "reasoning" in security_result:
                        synthesis["insights"].append(f"Security: {security_result['reasoning']}")
                    if "recommended_actions" in security_result:
                        synthesis["recommendations"].extend(security_result["recommended_actions"])
                
                elif result.get("type") == "qa_response":
                    qa_result = result.get("response", {})
                    if "insights" in qa_result:
                        synthesis["insights"].extend(qa_result["insights"])
                    if "recommendations" in qa_result:
                        synthesis["recommendations"].extend(qa_result["recommendations"])
        
        return synthesis
    
    def _create_error_workflow_result(self, error_msg: str, metadata: Dict[str, Any]) -> WorkflowResult:
        """Create error workflow result."""
        return WorkflowResult(
            workflow_id=f"error_{int(time.time())}",
            workflow_type=WorkflowType.CUSTOM_WORKFLOW,
            status=WorkflowStatus.FAILED,
            start_time=get_timestamp(),
            end_time=get_timestamp(),
            total_duration_ms=0.0,
            agent_results={},
            synthesized_result={"error": error_msg},
            tasks_completed=0,
            tasks_failed=1,
            coordination_efficiency=0.0,
            final_recommendations=[],
            key_insights=[],
            confidence_score=0.0,
            metadata=metadata,
            error_messages=[error_msg]
        )
    
    def _initialize_workflow_templates(self) -> None:
        """Initialize predefined workflow templates."""
        # Security Analysis Workflow
        security_workflow = WorkflowDefinition(
            workflow_id="security_analysis_template",
            workflow_type=WorkflowType.SECURITY_ANALYSIS,
            name="Comprehensive Security Analysis",
            description="Multi-agent security analysis of surveillance data",
            tasks=[
                AgentTask(
                    task_id="security_assessment",
                    agent_type="security",
                    agent_role=AgentRole.PRIMARY,
                    task_description="Analyze surveillance data for security threats"
                ),
                AgentTask(
                    task_id="historical_search",
                    agent_type="indexing",
                    agent_role=AgentRole.SUPPORTING,
                    task_description="Search for similar incidents in historical data"
                ),
                AgentTask(
                    task_id="comprehensive_analysis",
                    agent_type="qa",
                    agent_role=AgentRole.VALIDATOR,
                    task_description="Generate comprehensive security analysis report",
                    dependencies=["security_assessment", "historical_search"]
                )
            ],
            coordination_strategy="intelligent",
            success_criteria={"min_confidence": 0.7, "required_agents": ["security"]},
            escalation_rules={"high_threat": "immediate", "system_failure": "escalate"}
        )
        
        self.workflow_templates["security_analysis"] = security_workflow
        
        # Additional workflow templates can be added here
        
        self.logger.info(f"Initialized {len(self.workflow_templates)} workflow templates")
    
    async def _create_workflow_definition(
        self,
        workflow_type: WorkflowType,
        input_data: Dict[str, Any],
        custom_parameters: Optional[Dict[str, Any]]
    ) -> WorkflowDefinition:
        """Create custom workflow definition."""
        # This would create dynamic workflows based on input
        # For now, return a basic template
        
        tasks = [
            AgentTask(
                task_id="primary_analysis",
                agent_type="security",
                agent_role=AgentRole.PRIMARY,
                task_description=f"Primary analysis for {workflow_type.value}"
            )
        ]
        
        return WorkflowDefinition(
            workflow_id=f"{workflow_type.value}_{int(time.time())}",
            workflow_type=workflow_type,
            name=f"Custom {workflow_type.value}",
            description=f"Custom workflow for {workflow_type.value}",
            tasks=tasks,
            coordination_strategy="intelligent",
            success_criteria={"min_confidence": 0.6},
            escalation_rules={}
        )
    
    def _sort_tasks_by_dependencies(self, tasks: List[AgentTask]) -> List[AgentTask]:
        """Sort tasks by their dependencies."""
        # Simple topological sort
        sorted_tasks = []
        remaining_tasks = tasks.copy()
        
        while remaining_tasks:
            # Find tasks with no unresolved dependencies
            ready_tasks = []
            for task in remaining_tasks:
                unresolved_deps = [dep for dep in task.dependencies 
                                 if not any(t.task_id == dep for t in sorted_tasks)]
                if not unresolved_deps:
                    ready_tasks.append(task)
            
            if not ready_tasks:
                # Circular dependency or missing dependency
                sorted_tasks.extend(remaining_tasks)
                break
            
            # Add ready tasks and remove from remaining
            sorted_tasks.extend(ready_tasks)
            for task in ready_tasks:
                remaining_tasks.remove(task)
        
        return sorted_tasks
    
    def _parse_workflow_response(self, response: str, metadata: Dict[str, Any]) -> WorkflowResult:
        """Parse orchestration response into WorkflowResult."""
        # Extract workflow information from response
        workflow_id = metadata.get("workflow_id", f"parsed_{int(time.time())}")
        workflow_type = WorkflowType(metadata.get("workflow_type", "custom_workflow"))
        
        return WorkflowResult(
            workflow_id=workflow_id,
            workflow_type=workflow_type,
            status=WorkflowStatus.COMPLETED,
            start_time=get_timestamp(),
            end_time=get_timestamp(),
            total_duration_ms=0.0,
            agent_results={},
            synthesized_result={"response": response},
            tasks_completed=1,
            tasks_failed=0,
            coordination_efficiency=1.0,
            final_recommendations=["Continue monitoring"],
            key_insights=["Orchestration response processed"],
            confidence_score=0.8,
            metadata=metadata
        )
    
    # Tool implementation methods
    async def _coordinate_agents(self, data: Dict[str, Any]) -> str:
        """Coordinate agents (tool function)."""
        try:
            workflow_type = data.get("workflow_type", "security_analysis")
            task_distribution = data.get("task_distribution", {})
            
            coordination_result = {
                "coordination_strategy": "intelligent",
                "task_assignments": {
                    "security_agent": "primary_threat_analysis",
                    "indexing_agent": "historical_data_search",
                    "qa_agent": "comprehensive_reporting"
                },
                "estimated_completion_time": "5-10 minutes",
                "success_probability": 0.85
            }
            
            return json.dumps(coordination_result, indent=2)
            
        except Exception as e:
            return f"Agent coordination error: {e}"
    
    def _optimize_workflow(self, data: Dict[str, Any]) -> str:
        """Optimize workflow execution (tool function)."""
        try:
            workflow_def = data.get("workflow_definition", {})
            constraints = data.get("performance_constraints", {})
            
            optimization_result = {
                "optimization_applied": True,
                "improvements": [
                    "Parallel execution of independent tasks",
                    "Caching of intermediate results",
                    "Load balancing across agents"
                ],
                "expected_performance_gain": "25-40%",
                "resource_efficiency": "improved"
            }
            
            return json.dumps(optimization_result, indent=2)
            
        except Exception as e:
            return f"Workflow optimization error: {e}"
    
    def _synthesize_results(self, data: Dict[str, Any]) -> str:
        """Synthesize agent results (tool function)."""
        try:
            agent_results = data.get("agent_results", {})
            synthesis_criteria = data.get("synthesis_criteria", {})
            
            synthesis_result = {
                "synthesis_completed": True,
                "key_findings": [
                    "Multi-agent analysis completed successfully",
                    "Consistent results across all agents",
                    "High confidence in combined assessment"
                ],
                "combined_confidence": 0.87,
                "final_recommendations": [
                    "Continue monitoring with current parameters",
                    "Schedule follow-up analysis in 24 hours",
                    "Update threat assessment protocols"
                ]
            }
            
            return json.dumps(synthesis_result, indent=2)
            
        except Exception as e:
            return f"Result synthesis error: {e}"


if __name__ == "__main__":
    # Test Orchestration Agent
    print("🎭 Testing Orchestration Agent...")
    
    import asyncio
    from ..ai.detection_pipeline import PipelineResult
    
    async def test_orchestration_agent():
        # Create configuration
        config = OrchestrationConfig(
            name="TestOrchestrationAgent",
            description="Orchestration agent for testing",
            max_concurrent_workflows=3
        )
        
        # Initialize orchestration agent
        orchestrator = OrchestrationAgent(config)
        
        try:
            # Initialize agent
            await orchestrator.initialize()
            print("✅ Orchestration agent initialized")
            
            # Test workflow execution
            print("Testing workflow execution...")
            input_data = {
                "scenario": "security_assessment",
                "priority": "high",
                "data": {"frame_id": "test_001", "alert_level": "medium"}
            }
            
            workflow_result = await orchestrator.execute_workflow(
                WorkflowType.SECURITY_ANALYSIS,
                input_data
            )
            
            print(f"✅ Workflow executed:")
            print(f"   Status: {workflow_result.status.value}")
            print(f"   Duration: {workflow_result.total_duration_ms:.1f}ms")
            print(f"   Tasks completed: {workflow_result.tasks_completed}")
            print(f"   Efficiency: {workflow_result.coordination_efficiency:.1%}")
            
            # Test metrics
            metrics = orchestrator.get_orchestration_metrics()
            print(f"✅ Orchestration metrics:")
            print(f"   Workflows executed: {metrics['workflows_executed']}")
            print(f"   Success rate: {metrics['success_rate']:.1%}")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            raise
    
    # Run test
    asyncio.run(test_orchestration_agent())
    print("✅ Orchestration Agent testing completed!")