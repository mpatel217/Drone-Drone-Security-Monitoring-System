#!/usr/bin/env python3
"""
Security Alert Agent for Drone Security Agent System.

This agent provides autonomous security threat assessment, alert generation,
and intelligent decision-making for surveillance scenarios using LangChain
and advanced reasoning capabilities.
"""

import json
import time
import asyncio
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime

# LangChain imports
try:
    from langchain.tools import BaseTool, tool
    from langchain.schema import ToolException
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False

from ..config.constants import ALERT_TYPES, SECURITY_ZONES
from ..utils.exceptions import AgentError, ValidationError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp
from ..ai.detection_pipeline import PipelineResult
from ..ai.vlm_analyzer import VLMAnalysisResult, ThreatLevel
from ..ai.yolo_detector import DetectionResult
from .base_agent import BaseAgent, AgentConfig, AgentResponse


class AlertPriority(Enum):
    """Alert priority levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class AlertAction(Enum):
    """Recommended alert actions."""
    MONITOR = "monitor"
    INVESTIGATE = "investigate"
    DISPATCH_SECURITY = "dispatch_security"
    LOCKDOWN = "lockdown"
    EVACUATE = "evacuate"
    CONTACT_AUTHORITIES = "contact_authorities"


class AlertStatus(Enum):
    """Alert processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    FALSE_POSITIVE = "false_positive"


@dataclass
class SecurityAgentConfig(AgentConfig):
    """Configuration for Security Alert Agent."""
    alert_threshold_low: float = 0.3
    alert_threshold_medium: float = 0.6
    alert_threshold_high: float = 0.8
    enable_auto_escalation: bool = True
    max_concurrent_alerts: int = 10
    alert_memory_hours: int = 24
    enable_learning: bool = True
    confidence_threshold: float = 0.7
    
    def __post_init__(self):
        if not self.custom_instructions:
            self.custom_instructions = """You are a security analysis expert for drone surveillance systems.
            Your role is to analyze surveillance data, assess threats, and make intelligent decisions about security alerts.
            Always provide clear reasoning for your decisions and recommend appropriate actions."""


@dataclass
class AlertDecision:
    """Security alert decision with reasoning."""
    alert_id: str
    priority: AlertPriority
    confidence: float
    threat_type: str
    threat_description: str
    reasoning: str
    recommended_actions: List[AlertAction]
    estimated_response_time: Optional[int]  # minutes
    affected_zones: List[str]
    timestamp: str
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['priority'] = self.priority.value
        data['recommended_actions'] = [action.value for action in self.recommended_actions]
        return data
    
    def is_critical(self) -> bool:
        """Check if alert is critical priority."""
        return self.priority in [AlertPriority.CRITICAL, AlertPriority.EMERGENCY]


@dataclass
class ThreatContext:
    """Context information for threat assessment."""
    location: Optional[Tuple[float, float]]  # GPS coordinates
    time_of_day: str
    weather_conditions: str
    historical_incidents: List[Dict[str, Any]]
    current_security_level: str
    personnel_status: Dict[str, Any]
    system_status: Dict[str, Any]


class SecurityAnalysisTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for analyzing security data."""
    
    name = "security_analysis"
    description = """Analyze surveillance data for security threats.
    Input should be JSON with: detections, vlm_analysis, confidence_scores, location"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute security analysis."""
        try:
            data = json.loads(query)
            return self.agent._analyze_security_data(data)
        except Exception as e:
            return f"Analysis failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of security analysis."""
        return self._run(query)


class ThreatAssessmentTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for threat level assessment."""
    
    name = "threat_assessment"
    description = """Assess threat level based on multiple data sources.
    Input should be JSON with: threat_indicators, context, historical_data"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute threat assessment."""
        try:
            data = json.loads(query)
            return self.agent._assess_threat_level(data)
        except Exception as e:
            return f"Assessment failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of threat assessment."""
        return self._run(query)


class AlertRecommendationTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for generating alert recommendations."""
    
    name = "alert_recommendation"
    description = """Generate recommended actions for security alerts.
    Input should be JSON with: threat_level, context, resources_available"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Generate alert recommendations."""
        try:
            data = json.loads(query)
            return self.agent._generate_recommendations(data)
        except Exception as e:
            return f"Recommendation failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of alert recommendations."""
        return self._run(query)


class SecurityAlertAgent(BaseAgent):
    """
    Security Alert Agent for autonomous threat assessment and alerting.
    
    This agent analyzes surveillance data, assesses security threats,
    and makes intelligent decisions about alerts and responses using
    LangChain-powered reasoning and decision-making capabilities.
    """
    
    def __init__(self, config: SecurityAgentConfig = None):
        """
        Initialize Security Alert Agent.
        
        Args:
            config: Security agent configuration
        """
        if config is None:
            config = SecurityAgentConfig(
                name="SecurityAlertAgent",
                description="Autonomous security threat assessment and alerting"
            )
        
        super().__init__(config)
        
        # Security-specific state
        self.active_alerts: Dict[str, AlertDecision] = {}
        self.alert_history: List[AlertDecision] = []
        self.threat_patterns: Dict[str, Any] = {}
        self.security_context: Optional[ThreatContext] = None
        
        # Performance tracking
        self.alerts_processed = 0
        self.false_positives = 0
        self.escalations = 0
        self.response_times: List[float] = []
        
        self.logger.info("Security Alert Agent initialized")
    
    def _setup_tools(self) -> List[Any]:
        """Setup security analysis tools."""
        if not LANGCHAIN_AVAILABLE:
            return []
        
        return [
            SecurityAnalysisTool(self),
            ThreatAssessmentTool(self),
            AlertRecommendationTool(self)
        ]
    
    def _create_system_prompt(self) -> str:
        """Create security agent system prompt."""
        return f"""You are an expert Security Alert Agent for a drone surveillance system.

Your responsibilities:
1. Analyze surveillance data from multiple AI models (YOLO detection, VLM analysis, CLIP embeddings)
2. Assess security threats and determine appropriate alert levels
3. Provide clear reasoning for all security decisions
4. Recommend specific actions based on threat assessment
5. Consider context like location, time, weather, and historical patterns

Alert Priority Levels:
- LOW: Minor anomalies requiring monitoring
- MEDIUM: Suspicious activities requiring investigation  
- HIGH: Probable security threats requiring immediate attention
- CRITICAL: Confirmed threats requiring emergency response
- EMERGENCY: Imminent danger requiring immediate evacuation/lockdown

Available Actions:
- MONITOR: Continue observation
- INVESTIGATE: Send personnel to investigate
- DISPATCH_SECURITY: Deploy security team
- LOCKDOWN: Initiate facility lockdown
- EVACUATE: Begin evacuation procedures
- CONTACT_AUTHORITIES: Alert law enforcement

Always provide:
1. Clear threat assessment with confidence level
2. Specific reasoning for your decision
3. Recommended priority level and actions
4. Estimated response time requirements
5. Affected security zones

Use the available tools to analyze data and make informed decisions.
{self.config.custom_instructions or ''}"""
    
    def _process_response(self, response: str, metadata: Dict[str, Any]) -> AlertDecision:
        """Process agent response into AlertDecision."""
        try:
            # Parse agent response for structured decision
            alert_data = self._parse_alert_response(response, metadata)
            
            # Create alert decision
            alert_decision = AlertDecision(
                alert_id=f"alert_{int(time.time())}_{self.alerts_processed}",
                priority=alert_data.get('priority', AlertPriority.LOW),
                confidence=alert_data.get('confidence', 0.5),
                threat_type=alert_data.get('threat_type', 'unknown'),
                threat_description=alert_data.get('description', response[:200]),
                reasoning=alert_data.get('reasoning', 'No specific reasoning provided'),
                recommended_actions=alert_data.get('actions', [AlertAction.MONITOR]),
                estimated_response_time=alert_data.get('response_time'),
                affected_zones=alert_data.get('zones', ['unknown']),
                timestamp=get_timestamp(),
                metadata=metadata
            )
            
            # Store alert
            self.active_alerts[alert_decision.alert_id] = alert_decision
            self.alert_history.append(alert_decision)
            self.alerts_processed += 1
            
            return alert_decision
            
        except Exception as e:
            self.logger.error(f"Failed to process alert response: {e}")
            # Return default alert
            return AlertDecision(
                alert_id=f"error_alert_{int(time.time())}",
                priority=AlertPriority.LOW,
                confidence=0.0,
                threat_type="processing_error",
                threat_description="Failed to process security analysis",
                reasoning=f"Error in response processing: {e}",
                recommended_actions=[AlertAction.MONITOR],
                estimated_response_time=None,
                affected_zones=[],
                timestamp=get_timestamp(),
                metadata=metadata
            )
    
    async def analyze_surveillance_data(
        self,
        pipeline_result: PipelineResult,
        context: Optional[ThreatContext] = None
    ) -> AlertDecision:
        """
        Analyze surveillance data and generate security alert decision.
        
        Args:
            pipeline_result: Result from AI detection pipeline
            context: Additional threat context
            
        Returns:
            Security alert decision
        """
        self.logger.info(f"Analyzing surveillance data for image: {pipeline_result.image_id}")
        
        # Prepare analysis context
        analysis_context = {
            "image_id": pipeline_result.image_id,
            "ai_pipeline_result": {
                "alert_level": pipeline_result.security_alert_level,
                "confidence": pipeline_result.combined_confidence,
                "key_findings": pipeline_result.key_findings,
                "processing_time": pipeline_result.total_processing_time_ms
            }
        }
        
        # Add detection results
        if pipeline_result.detection_result:
            analysis_context["detections"] = {
                "count": len(pipeline_result.detection_result.detections),
                "classes": [det.class_name for det in pipeline_result.detection_result.detections],
                "confidences": [det.confidence for det in pipeline_result.detection_result.detections]
            }
        
        # Add VLM analysis
        if pipeline_result.vlm_result:
            analysis_context["vlm_analysis"] = {
                "description": pipeline_result.vlm_result.description,
                "threat_level": pipeline_result.vlm_result.security_analysis.threat_level.value if pipeline_result.vlm_result.security_analysis else "none",
                "suspicious_activities": pipeline_result.vlm_result.security_analysis.suspicious_activities if pipeline_result.vlm_result.security_analysis else [],
                "confidence": pipeline_result.vlm_result.confidence_score
            }
        
        # Add context information
        if context:
            analysis_context["threat_context"] = {
                "location": context.location,
                "time_of_day": context.time_of_day,
                "weather": context.weather_conditions,
                "security_level": context.current_security_level
            }
        
        # Create analysis prompt
        analysis_prompt = f"""Analyze the following surveillance data for security threats:

Pipeline Analysis Results:
- Alert Level: {pipeline_result.security_alert_level}
- Combined Confidence: {pipeline_result.combined_confidence:.2f}
- Key Findings: {', '.join(pipeline_result.key_findings)}

Detection Information:
{json.dumps(analysis_context.get('detections', {}), indent=2)}

VLM Analysis:
{json.dumps(analysis_context.get('vlm_analysis', {}), indent=2)}

Context:
{json.dumps(analysis_context.get('threat_context', {}), indent=2)}

Please provide a comprehensive security assessment including:
1. Threat priority level (LOW/MEDIUM/HIGH/CRITICAL/EMERGENCY)
2. Confidence in your assessment (0.0-1.0)
3. Specific threat type and description
4. Clear reasoning for your decision
5. Recommended actions
6. Estimated response time needed
7. Affected security zones

Format your response with clear sections for each element."""
        
        # Process through agent
        response = await self.process(analysis_prompt, analysis_context)
        
        # Extract alert decision
        if isinstance(response, AgentResponse):
            # Parse the agent response to create alert decision
            alert_decision = self._process_response(response.response_text, analysis_context)
            
            self.logger.info(f"Security analysis completed", extra={
                "alert_id": alert_decision.alert_id,
                "priority": alert_decision.priority.value,
                "confidence": alert_decision.confidence,
                "threat_type": alert_decision.threat_type
            })
            
            return alert_decision
        
        # Fallback if processing failed
        return AlertDecision(
            alert_id=f"fallback_{int(time.time())}",
            priority=AlertPriority.LOW,
            confidence=0.5,
            threat_type="analysis_incomplete",
            threat_description="Security analysis could not be completed",
            reasoning="Agent processing failed",
            recommended_actions=[AlertAction.MONITOR],
            estimated_response_time=None,
            affected_zones=[],
            timestamp=get_timestamp(),
            metadata=analysis_context
        )
    
    def update_threat_context(self, context: ThreatContext) -> None:
        """Update the agent's threat context."""
        self.security_context = context
        self.logger.info("Threat context updated", extra={
            "location": context.location,
            "security_level": context.current_security_level
        })
    
    def get_active_alerts(self, priority_filter: Optional[AlertPriority] = None) -> List[AlertDecision]:
        """Get currently active alerts."""
        alerts = list(self.active_alerts.values())
        
        if priority_filter:
            alerts = [alert for alert in alerts if alert.priority == priority_filter]
        
        return sorted(alerts, key=lambda x: x.timestamp, reverse=True)
    
    def resolve_alert(self, alert_id: str, resolution: str = "resolved") -> bool:
        """Mark an alert as resolved."""
        if alert_id in self.active_alerts:
            del self.active_alerts[alert_id]
            self.logger.info(f"Alert resolved: {alert_id}", extra={"resolution": resolution})
            return True
        return False
    
    def get_security_metrics(self) -> Dict[str, Any]:
        """Get security agent performance metrics."""
        base_metrics = self.get_performance_metrics()
        
        # Calculate security-specific metrics
        avg_response_time = sum(self.response_times) / len(self.response_times) if self.response_times else 0
        false_positive_rate = self.false_positives / max(self.alerts_processed, 1)
        escalation_rate = self.escalations / max(self.alerts_processed, 1)
        
        # Alert distribution
        alert_distribution = {}
        for alert in self.alert_history:
            priority = alert.priority.value
            alert_distribution[priority] = alert_distribution.get(priority, 0) + 1
        
        security_metrics = {
            "alerts_processed": self.alerts_processed,
            "active_alerts": len(self.active_alerts),
            "false_positive_rate": false_positive_rate,
            "escalation_rate": escalation_rate,
            "average_response_time_ms": avg_response_time,
            "alert_distribution": alert_distribution,
            "critical_alerts_24h": len([a for a in self.alert_history if a.is_critical()]),
            "threat_patterns_learned": len(self.threat_patterns)
        }
        
        return {**base_metrics, **security_metrics}
    
    def _analyze_security_data(self, data: Dict[str, Any]) -> str:
        """Analyze security data (tool function)."""
        try:
            detections = data.get('detections', [])
            vlm_analysis = data.get('vlm_analysis', {})
            location = data.get('location')
            
            # Perform analysis logic
            threat_score = 0.0
            threat_indicators = []
            
            # Analyze detections
            if detections:
                high_conf_detections = [d for d in detections if d.get('confidence', 0) > 0.8]
                threat_score += len(high_conf_detections) * 0.2
                
                # Check for security-relevant objects
                security_objects = ['person', 'vehicle', 'weapon']
                for detection in detections:
                    if any(obj in detection.get('class_name', '').lower() for obj in security_objects):
                        threat_indicators.append(f"Detected {detection.get('class_name')} with {detection.get('confidence', 0):.1%} confidence")
                        threat_score += 0.3
            
            # Analyze VLM results
            vlm_threat = vlm_analysis.get('threat_level', 'none')
            if vlm_threat in ['high', 'critical']:
                threat_score += 0.4
                threat_indicators.append(f"VLM analysis indicates {vlm_threat} threat level")
            
            suspicious_activities = vlm_analysis.get('suspicious_activities', [])
            if suspicious_activities:
                threat_score += len(suspicious_activities) * 0.1
                threat_indicators.extend(suspicious_activities)
            
            # Generate analysis summary
            analysis_result = {
                "threat_score": min(threat_score, 1.0),
                "threat_indicators": threat_indicators,
                "confidence": 0.8 if threat_indicators else 0.4,
                "summary": f"Analysis complete. Threat score: {threat_score:.2f}, {len(threat_indicators)} indicators found."
            }
            
            return json.dumps(analysis_result)
            
        except Exception as e:
            return f"Security analysis failed: {e}"
    
    def _assess_threat_level(self, data: Dict[str, Any]) -> str:
        """Assess threat level (tool function)."""
        try:
            threat_indicators = data.get('threat_indicators', [])
            context = data.get('context', {})
            
            # Base threat level assessment
            if len(threat_indicators) == 0:
                threat_level = "LOW"
            elif len(threat_indicators) <= 2:
                threat_level = "MEDIUM"
            elif len(threat_indicators) <= 4:
                threat_level = "HIGH"
            else:
                threat_level = "CRITICAL"
            
            # Adjust based on context
            security_level = context.get('security_level', 'normal')
            if security_level == 'high' and threat_level in ['MEDIUM', 'HIGH']:
                threat_level = "CRITICAL"
            
            time_of_day = context.get('time_of_day', 'day')
            if time_of_day == 'night' and len(threat_indicators) > 1:
                # Escalate night threats
                level_map = {'LOW': 'MEDIUM', 'MEDIUM': 'HIGH', 'HIGH': 'CRITICAL'}
                threat_level = level_map.get(threat_level, threat_level)
            
            assessment = {
                "threat_level": threat_level,
                "reasoning": f"Based on {len(threat_indicators)} indicators and {security_level} security context",
                "confidence": 0.85
            }
            
            return json.dumps(assessment)
            
        except Exception as e:
            return f"Threat assessment failed: {e}"
    
    def _generate_recommendations(self, data: Dict[str, Any]) -> str:
        """Generate alert recommendations (tool function)."""
        try:
            threat_level = data.get('threat_level', 'LOW')
            context = data.get('context', {})
            resources = data.get('resources_available', {})
            
            # Base recommendations by threat level
            recommendations_map = {
                'LOW': [AlertAction.MONITOR],
                'MEDIUM': [AlertAction.MONITOR, AlertAction.INVESTIGATE],
                'HIGH': [AlertAction.INVESTIGATE, AlertAction.DISPATCH_SECURITY],
                'CRITICAL': [AlertAction.DISPATCH_SECURITY, AlertAction.LOCKDOWN],
                'EMERGENCY': [AlertAction.LOCKDOWN, AlertAction.EVACUATE, AlertAction.CONTACT_AUTHORITIES]
            }
            
            base_actions = recommendations_map.get(threat_level, [AlertAction.MONITOR])
            
            # Estimate response time
            response_times = {
                'LOW': 30, 'MEDIUM': 15, 'HIGH': 5, 'CRITICAL': 2, 'EMERGENCY': 1
            }
            response_time = response_times.get(threat_level, 30)
            
            recommendations = {
                "recommended_actions": [action.value for action in base_actions],
                "response_time_minutes": response_time,
                "priority_justification": f"{threat_level} threat level requires {response_time} minute response",
                "additional_notes": "Consider current security posture and available resources"
            }
            
            return json.dumps(recommendations)
            
        except Exception as e:
            return f"Recommendation generation failed: {e}"
    
    def _parse_alert_response(self, response: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Parse agent response into structured alert data."""
        # Default alert data
        alert_data = {
            'priority': AlertPriority.LOW,
            'confidence': 0.5,
            'threat_type': 'general',
            'description': response[:200],
            'reasoning': 'Agent analysis',
            'actions': [AlertAction.MONITOR],
            'response_time': 30,
            'zones': ['general']
        }
        
        try:
            response_lower = response.lower()
            
            # Parse priority
            if 'emergency' in response_lower:
                alert_data['priority'] = AlertPriority.EMERGENCY
            elif 'critical' in response_lower:
                alert_data['priority'] = AlertPriority.CRITICAL
            elif 'high' in response_lower:
                alert_data['priority'] = AlertPriority.HIGH
            elif 'medium' in response_lower:
                alert_data['priority'] = AlertPriority.MEDIUM
            
            # Parse confidence
            if 'high confidence' in response_lower or 'very confident' in response_lower:
                alert_data['confidence'] = 0.9
            elif 'confident' in response_lower:
                alert_data['confidence'] = 0.8
            elif 'uncertain' in response_lower or 'low confidence' in response_lower:
                alert_data['confidence'] = 0.4
            
            # Parse threat type
            threat_keywords = {
                'suspicious person': 'suspicious_person',
                'unauthorized vehicle': 'unauthorized_vehicle', 
                'weapon': 'weapon_detection',
                'intrusion': 'perimeter_breach',
                'crowd': 'crowd_gathering'
            }
            
            for keyword, threat_type in threat_keywords.items():
                if keyword in response_lower:
                    alert_data['threat_type'] = threat_type
                    break
            
            # Parse actions
            actions = []
            if 'monitor' in response_lower:
                actions.append(AlertAction.MONITOR)
            if 'investigate' in response_lower:
                actions.append(AlertAction.INVESTIGATE)
            if 'dispatch' in response_lower or 'security' in response_lower:
                actions.append(AlertAction.DISPATCH_SECURITY)
            if 'lockdown' in response_lower:
                actions.append(AlertAction.LOCKDOWN)
            if 'evacuate' in response_lower:
                actions.append(AlertAction.EVACUATE)
            if 'authorities' in response_lower or 'police' in response_lower:
                actions.append(AlertAction.CONTACT_AUTHORITIES)
            
            if actions:
                alert_data['actions'] = actions
            
            # Extract reasoning
            reasoning_lines = [line.strip() for line in response.split('\n') 
                             if any(keyword in line.lower() for keyword in ['because', 'since', 'due to', 'reason'])]
            if reasoning_lines:
                alert_data['reasoning'] = reasoning_lines[0]
            
        except Exception as e:
            self.logger.warning(f"Failed to parse alert response: {e}")
        
        return alert_data


if __name__ == "__main__":
    # Test Security Alert Agent
    print("🛡️ Testing Security Alert Agent...")
    
    import asyncio
    from ..ai.detection_pipeline import PipelineResult
    
    async def test_security_agent():
        # Create configuration
        config = SecurityAgentConfig(
            name="TestSecurityAgent",
            description="Security agent for testing",
            model_name="gpt-3.5-turbo"
        )
        
        # Initialize agent
        agent = SecurityAlertAgent(config)
        
        try:
            # Initialize
            await agent.initialize()
            print("✅ Security agent initialized")
            
            # Create mock pipeline result for testing
            mock_pipeline_result = type('MockPipelineResult', (), {
                'image_id': 'test_001',
                'security_alert_level': 'medium',
                'combined_confidence': 0.75,
                'key_findings': ['suspicious person detected', 'unusual movement pattern'],
                'total_processing_time_ms': 250.0,
                'detection_result': None,
                'vlm_result': None
            })()
            
            # Test security analysis
            print("Testing security analysis...")
            alert_decision = await agent.analyze_surveillance_data(mock_pipeline_result)
            
            print(f"✅ Alert generated:")
            print(f"   ID: {alert_decision.alert_id}")
            print(f"   Priority: {alert_decision.priority.value}")
            print(f"   Confidence: {alert_decision.confidence:.2f}")
            print(f"   Threat Type: {alert_decision.threat_type}")
            print(f"   Actions: {[a.value for a in alert_decision.recommended_actions]}")
            
            # Test metrics
            metrics = agent.get_security_metrics()
            print(f"✅ Security metrics:")
            print(f"   Alerts processed: {metrics['alerts_processed']}")
            print(f"   Active alerts: {metrics['active_alerts']}")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            raise
    
    # Run test
    asyncio.run(test_security_agent())
    print("✅ Security Alert Agent testing completed!")