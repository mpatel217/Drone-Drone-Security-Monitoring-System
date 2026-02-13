#!/usr/bin/env python3
"""
Base Agent Framework for LangChain-powered Drone Security Agents.

This module provides the foundational architecture for all LangChain agents
in the drone security system, including memory management, tool integration,
and reasoning capabilities.
"""

import time
import json
import asyncio
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Union, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum

# LangChain imports
try:
    from langchain.agents import AgentExecutor, create_openai_functions_agent
    from langchain.agents.agent_types import AgentType
    from langchain.memory import ConversationBufferWindowMemory
    from langchain.tools import BaseTool, tool
    from langchain.schema import AgentAction, AgentFinish
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
    from langchain_openai import ChatOpenAI
    from langchain.callbacks.base import BaseCallbackHandler
    LANGCHAIN_AVAILABLE = True
except ImportError:
    # Fallback for testing without LangChain
    LANGCHAIN_AVAILABLE = False

from ..config.constants import ALERT_TYPES, SECURITY_ZONES
from ..config.settings import get_settings
from ..utils.exceptions import AgentError, ModelError, ValidationError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp, format_duration


class AgentStatus(Enum):
    """Agent operational status."""
    INACTIVE = "inactive"
    INITIALIZING = "initializing"
    READY = "ready"
    PROCESSING = "processing"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class AgentCapability(Enum):
    """Agent capability types."""
    REASONING = "reasoning"
    MEMORY = "memory"
    TOOL_USE = "tool_use"
    CONVERSATION = "conversation"
    PLANNING = "planning"
    LEARNING = "learning"


@dataclass
class AgentConfig:
    """Base configuration for all agents."""
    name: str
    description: str
    model_name: str = "gpt-3.5-turbo"
    temperature: float = 0.7
    max_tokens: int = 1000
    memory_window: int = 10
    enable_memory: bool = True
    enable_tools: bool = True
    timeout_seconds: float = 30.0
    max_retries: int = 3
    custom_instructions: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class AgentResponse:
    """Standard agent response format."""
    agent_name: str
    response_text: str
    reasoning: Optional[str]
    confidence: float
    tools_used: List[str]
    processing_time_ms: float
    timestamp: str
    metadata: Dict[str, Any]
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class DroneSecurityCallbackHandler(BaseCallbackHandler if LANGCHAIN_AVAILABLE else object):
    """Custom callback handler for drone security agents."""
    
    def __init__(self, agent_name: str, logger):
        self.agent_name = agent_name
        self.logger = logger
        self.start_time = None
        self.tool_calls = []
    
    def on_agent_action(self, action: 'AgentAction', **kwargs) -> Any:
        """Called when agent takes an action."""
        self.logger.debug(f"[{self.agent_name}] Action: {action.tool} - {action.tool_input}")
        self.tool_calls.append(action.tool)
    
    def on_agent_finish(self, finish: 'AgentFinish', **kwargs) -> Any:
        """Called when agent finishes."""
        self.logger.debug(f"[{self.agent_name}] Finished: {finish.return_values}")
    
    def on_llm_start(self, serialized: Dict[str, Any], prompts: List[str], **kwargs) -> Any:
        """Called when LLM starts."""
        self.start_time = time.time()
        self.logger.debug(f"[{self.agent_name}] LLM started")
    
    def on_llm_end(self, response, **kwargs) -> Any:
        """Called when LLM ends."""
        if self.start_time:
            duration = (time.time() - self.start_time) * 1000
            self.logger.debug(f"[{self.agent_name}] LLM completed in {duration:.1f}ms")


class BaseAgent(ABC):
    """
    Base class for all LangChain-powered drone security agents.
    
    This class provides the foundational architecture including memory management,
    tool integration, error handling, and reasoning capabilities.
    """
    
    def __init__(self, config: AgentConfig):
        """
        Initialize base agent.
        
        Args:
            config: Agent configuration
        """
        self.config = config
        self.settings = get_settings()
        self.logger = get_logger(f"agent_{config.name.lower()}")
        
        # Agent state
        self.status = AgentStatus.INACTIVE
        self.capabilities: List[AgentCapability] = []
        self.tools = []
        self.memory = None
        self.agent_executor = None
        
        # Performance tracking
        self.total_interactions = 0
        self.successful_interactions = 0
        self.total_processing_time = 0.0
        self.error_count = 0
        
        # Callback handler
        self.callback_handler = DroneSecurityCallbackHandler(config.name, self.logger)
        
        self.logger.info(f"Base agent initialized: {config.name}", extra={
            "model": config.model_name,
            "temperature": config.temperature
        })
    
    @abstractmethod
    def _setup_tools(self) -> List[Any]:
        """
        Setup agent-specific tools.
        
        Returns:
            List of LangChain tools
        """
        pass
    
    @abstractmethod
    def _create_system_prompt(self) -> str:
        """
        Create agent-specific system prompt.
        
        Returns:
            System prompt string
        """
        pass
    
    @abstractmethod
    def _process_response(self, response: str, metadata: Dict[str, Any]) -> Any:
        """
        Process agent response into appropriate format.
        
        Args:
            response: Raw agent response
            metadata: Additional metadata
            
        Returns:
            Processed response
        """
        pass
    
    async def initialize(self) -> bool:
        """
        Initialize the agent with LangChain components.
        
        Returns:
            True if initialization successful
        """
        try:
            self.status = AgentStatus.INITIALIZING
            self.logger.info(f"Initializing agent: {self.config.name}")
            
            if not LANGCHAIN_AVAILABLE:
                self.logger.warning("LangChain not available, using mock agent")
                self._setup_mock_agent()
                self.status = AgentStatus.READY
                return True
            
            # Setup tools
            self.tools = self._setup_tools()
            if self.tools:
                self.capabilities.append(AgentCapability.TOOL_USE)
            
            # Setup memory
            if self.config.enable_memory:
                self.memory = ConversationBufferWindowMemory(
                    memory_key="chat_history",
                    k=self.config.memory_window,
                    return_messages=True
                )
                self.capabilities.append(AgentCapability.MEMORY)
            
            # Setup LLM
            llm = ChatOpenAI(
                model=self.config.model_name,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                timeout=self.config.timeout_seconds
            )
            
            # Create prompt template
            system_prompt = self._create_system_prompt()
            
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", system_prompt),
                MessagesPlaceholder(variable_name="chat_history", optional=True),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad")
            ])
            
            # Create agent
            if self.tools:
                agent = create_openai_functions_agent(llm, self.tools, prompt_template)
            else:
                # Create a simple conversational agent if no tools
                agent = self._create_conversational_agent(llm, prompt_template)
            
            # Create agent executor
            self.agent_executor = AgentExecutor(
                agent=agent,
                tools=self.tools,
                memory=self.memory,
                callbacks=[self.callback_handler],
                verbose=self.settings.debug,
                max_iterations=5,
                max_execution_time=self.config.timeout_seconds
            )
            
            # Add capabilities
            self.capabilities.extend([
                AgentCapability.REASONING,
                AgentCapability.CONVERSATION
            ])
            
            self.status = AgentStatus.READY
            self.logger.info(f"Agent initialized successfully: {self.config.name}", extra={
                "capabilities": [cap.value for cap in self.capabilities],
                "tools": len(self.tools)
            })
            
            return True
            
        except Exception as e:
            self.status = AgentStatus.ERROR
            error_msg = f"Agent initialization failed: {e}"
            self.logger.error(error_msg)
            raise AgentError(error_msg)
    
    async def process(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> AgentResponse:
        """
        Process input through the agent.
        
        Args:
            input_text: Input text to process
            context: Optional context information
            
        Returns:
            Agent response
        """
        if self.status != AgentStatus.READY:
            raise AgentError(f"Agent not ready. Current status: {self.status.value}")
        
        start_time = time.time()
        self.status = AgentStatus.PROCESSING
        
        try:
            # Prepare input with context
            if context:
                enhanced_input = f"Context: {json.dumps(context)}\n\nQuery: {input_text}"
            else:
                enhanced_input = input_text
            
            # Process with retries
            response_text = None
            error_message = None
            
            for attempt in range(self.config.max_retries):
                try:
                    if self.agent_executor:
                        # Use LangChain agent
                        result = await self.agent_executor.ainvoke({
                            "input": enhanced_input
                        })
                        response_text = result.get("output", "No response generated")
                    else:
                        # Use mock agent
                        response_text = self._mock_process(enhanced_input)
                    
                    break  # Success, exit retry loop
                    
                except Exception as e:
                    self.logger.warning(f"Agent processing attempt {attempt + 1} failed: {e}")
                    if attempt == self.config.max_retries - 1:
                        error_message = str(e)
                        response_text = f"Processing failed after {self.config.max_retries} attempts"
            
            # Calculate metrics
            processing_time = (time.time() - start_time) * 1000
            self.total_processing_time += processing_time
            self.total_interactions += 1
            
            if error_message:
                self.error_count += 1
            else:
                self.successful_interactions += 1
            
            # Create response
            response = AgentResponse(
                agent_name=self.config.name,
                response_text=response_text,
                reasoning=self._extract_reasoning(response_text),
                confidence=self._calculate_confidence(response_text, error_message),
                tools_used=self.callback_handler.tool_calls.copy(),
                processing_time_ms=processing_time,
                timestamp=get_timestamp(),
                metadata=context or {},
                error_message=error_message
            )
            
            # Clear tool calls for next interaction
            self.callback_handler.tool_calls.clear()
            
            # Process response through agent-specific handler
            processed_response = self._process_response(response_text, context or {})
            
            self.logger.info(f"Agent processing completed: {self.config.name}", extra={
                "processing_time_ms": processing_time,
                "success": error_message is None,
                "tools_used": len(response.tools_used)
            })
            
            return response
            
        except Exception as e:
            self.error_count += 1
            error_msg = f"Agent processing error: {e}"
            self.logger.error(error_msg)
            
            return AgentResponse(
                agent_name=self.config.name,
                response_text="Processing failed due to error",
                reasoning=None,
                confidence=0.0,
                tools_used=[],
                processing_time_ms=(time.time() - start_time) * 1000,
                timestamp=get_timestamp(),
                metadata=context or {},
                error_message=error_msg
            )
        
        finally:
            self.status = AgentStatus.READY
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get agent performance metrics."""
        return {
            "total_interactions": self.total_interactions,
            "successful_interactions": self.successful_interactions,
            "error_count": self.error_count,
            "success_rate": self.successful_interactions / max(self.total_interactions, 1),
            "average_processing_time_ms": self.total_processing_time / max(self.total_interactions, 1),
            "capabilities": [cap.value for cap in self.capabilities],
            "status": self.status.value,
            "tools_available": len(self.tools)
        }
    
    def reset_metrics(self) -> None:
        """Reset performance metrics."""
        self.total_interactions = 0
        self.successful_interactions = 0
        self.total_processing_time = 0.0
        self.error_count = 0
        self.logger.info(f"Agent metrics reset: {self.config.name}")
    
    def _setup_mock_agent(self) -> None:
        """Setup mock agent for testing without LangChain."""
        self.capabilities = [
            AgentCapability.REASONING,
            AgentCapability.CONVERSATION
        ]
        self.logger.info("Mock agent setup completed")
    
    def _create_conversational_agent(self, llm: Any, prompt: Any) -> Any:
        """Create a conversational agent without tools."""
        # Simplified agent for conversation-only scenarios
        class ConversationalAgent:
            def __init__(self, llm, prompt):
                self.llm = llm
                self.prompt = prompt
            
            async def ainvoke(self, inputs):
                # Simple implementation for testing
                response = await self.llm.ainvoke(self.prompt.format(**inputs))
                return {"output": response.content}
        
        return ConversationalAgent(llm, prompt)
    
    def _mock_process(self, input_text: str) -> str:
        """Mock processing for testing without LangChain."""
        agent_type = self.config.name.lower()
        
        if "security" in agent_type:
            return f"Security analysis: Based on the input, I detect moderate security concerns. Recommend continued monitoring."
        elif "indexing" in agent_type:
            return f"Indexing result: Successfully processed and indexed the surveillance data. Found 3 relevant matches."
        elif "qa" in agent_type:
            return f"Analysis report: The surveillance data shows typical activity patterns with 2 minor anomalies detected."
        else:
            return f"Agent response: I've analyzed the input and generated appropriate recommendations."
    
    def _extract_reasoning(self, response_text: str) -> Optional[str]:
        """Extract reasoning from response text."""
        # Look for reasoning indicators
        reasoning_indicators = ["because", "therefore", "since", "due to", "analysis shows"]
        
        for line in response_text.split('\n'):
            if any(indicator in line.lower() for indicator in reasoning_indicators):
                return line.strip()
        
        return None
    
    def _calculate_confidence(self, response_text: str, error_message: Optional[str]) -> float:
        """Calculate confidence score for response."""
        if error_message:
            return 0.0
        
        # Simple heuristic based on response characteristics
        confidence = 0.5  # Base confidence
        
        # Higher confidence for longer, more detailed responses
        if len(response_text) > 100:
            confidence += 0.2
        
        # Higher confidence for responses with specific details
        if any(word in response_text.lower() for word in ["analysis", "detected", "found", "recommend"]):
            confidence += 0.2
        
        # Higher confidence if reasoning is present
        if self._extract_reasoning(response_text):
            confidence += 0.1
        
        return min(confidence, 1.0)


class AgentOrchestrator:
    """
    Orchestrates multiple agents for complex workflows.
    """
    
    def __init__(self):
        """Initialize agent orchestrator."""
        self.agents: Dict[str, BaseAgent] = {}
        self.workflows: Dict[str, List[str]] = {}
        self.logger = get_logger("agent_orchestrator")
    
    def register_agent(self, agent: BaseAgent) -> None:
        """Register an agent with the orchestrator."""
        self.agents[agent.config.name] = agent
        self.logger.info(f"Agent registered: {agent.config.name}")
    
    def create_workflow(self, name: str, agent_sequence: List[str]) -> None:
        """Create a workflow with agent sequence."""
        self.workflows[name] = agent_sequence
        self.logger.info(f"Workflow created: {name} with {len(agent_sequence)} agents")
    
    async def execute_workflow(self, workflow_name: str, input_data: str, context: Dict[str, Any] = None) -> List[AgentResponse]:
        """Execute a workflow through multiple agents."""
        if workflow_name not in self.workflows:
            raise AgentError(f"Workflow not found: {workflow_name}")
        
        results = []
        current_context = context or {}
        
        for agent_name in self.workflows[workflow_name]:
            if agent_name not in self.agents:
                raise AgentError(f"Agent not found: {agent_name}")
            
            agent = self.agents[agent_name]
            result = await agent.process(input_data, current_context)
            results.append(result)
            
            # Update context with previous results
            current_context[f"{agent_name}_result"] = result.response_text
        
        return results


if __name__ == "__main__":
    # Test base agent functionality
    print("🤖 Testing Base Agent Framework...")
    
    # Create test configuration
    config = AgentConfig(
        name="TestAgent",
        description="Test agent for validation",
        model_name="gpt-3.5-turbo",
        temperature=0.7
    )
    
    # Test without actual LangChain (mock mode)
    class TestAgent(BaseAgent):
        def _setup_tools(self):
            return []
        
        def _create_system_prompt(self):
            return "You are a test agent for the drone security system."
        
        def _process_response(self, response, metadata):
            return response
    
    async def run_test():
        agent = TestAgent(config)
        
        try:
            # Initialize agent
            success = await agent.initialize()
            print(f"✅ Agent initialization: {success}")
            
            # Test processing
            response = await agent.process("Test input message")
            print(f"✅ Agent processing: {response.agent_name}")
            print(f"   Response: {response.response_text[:50]}...")
            print(f"   Processing time: {response.processing_time_ms:.1f}ms")
            
            # Test metrics
            metrics = agent.get_performance_metrics()
            print(f"✅ Performance metrics: {metrics['total_interactions']} interactions")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
    
    # Run test
    import asyncio
    asyncio.run(run_test())
    
    print("✅ Base agent framework testing completed!")