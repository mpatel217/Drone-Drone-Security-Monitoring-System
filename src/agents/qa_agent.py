#!/usr/bin/env python3
"""
QA and Reporting Agent for Drone Security Agent System.

This agent provides comprehensive analysis, reporting, and question-answering
capabilities for surveillance data using LangChain for natural language
processing and intelligent reasoning about security patterns and trends.
"""

import json
import time
import asyncio
import sqlite3
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime, timedelta
from pathlib import Path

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
from ..utils.helpers import get_timestamp, format_duration
from ..ai.detection_pipeline import PipelineResult
from .base_agent import BaseAgent, AgentConfig, AgentResponse
from .security_agent import AlertDecision, SecurityAlertAgent
from .indexing_agent import IndexResult, FrameIndexingAgent


class ReportType(Enum):
    """Types of reports that can be generated."""
    SECURITY_SUMMARY = "security_summary"
    ACTIVITY_ANALYSIS = "activity_analysis"
    THREAT_ASSESSMENT = "threat_assessment"
    PERFORMANCE_REPORT = "performance_report"
    INCIDENT_REPORT = "incident_report"
    TREND_ANALYSIS = "trend_analysis"
    CUSTOM_ANALYSIS = "custom_analysis"


class QueryCategory(Enum):
    """Categories of QA queries."""
    FACTUAL = "factual"           # What, when, where questions
    ANALYTICAL = "analytical"     # Why, how questions requiring analysis
    COMPARATIVE = "comparative"   # Compare different time periods/areas
    PREDICTIVE = "predictive"     # Trend analysis and predictions
    ACTIONABLE = "actionable"     # What should be done questions


@dataclass
class QAAgentConfig(AgentConfig):
    """Configuration for QA and Reporting Agent."""
    report_retention_days: int = 365
    enable_trend_analysis: bool = True
    enable_predictive_insights: bool = True
    max_report_length: int = 5000
    include_visualizations: bool = False
    auto_generate_insights: bool = True
    
    def __post_init__(self):
        if not self.custom_instructions:
            self.custom_instructions = """You are an expert analyst and reporter for a drone surveillance system.
            Your role is to analyze surveillance data, generate comprehensive reports,
            and answer questions with deep insights and actionable recommendations.
            You excel at identifying patterns, trends, and providing strategic security insights."""


@dataclass
class QAQuery:
    """Question/query for the QA system."""
    query_id: str
    question: str
    category: QueryCategory
    context: Dict[str, Any]
    time_range: Optional[Tuple[datetime, datetime]]
    priority: str = "normal"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['category'] = self.category.value
        if self.time_range:
            data['time_range'] = [t.isoformat() for t in self.time_range]
        return data


@dataclass
class QAResponse:
    """Response from QA system."""
    response_id: str
    query: QAQuery
    answer: str
    supporting_evidence: List[Dict[str, Any]]
    confidence: float
    insights: List[str]
    recommendations: List[str]
    data_sources: List[str]
    processing_time_ms: float
    timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['query'] = self.query.to_dict()
        return data


@dataclass
class SecurityReport:
    """Comprehensive security report."""
    report_id: str
    report_type: ReportType
    title: str
    executive_summary: str
    detailed_analysis: str
    key_findings: List[str]
    recommendations: List[str]
    metrics: Dict[str, Any]
    time_period: Tuple[str, str]
    generated_by: str
    generation_time: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['report_type'] = self.report_type.value
        return data


class DataAnalysisTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for analyzing surveillance data patterns."""
    
    name = "data_analysis"
    description = """Analyze surveillance data for patterns, trends, and insights.
    Input should be JSON with: analysis_type, time_period, filters, metrics"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute data analysis."""
        try:
            data = json.loads(query)
            return self.agent._analyze_surveillance_patterns(data)
        except Exception as e:
            return f"Data analysis failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of data analysis."""
        return self._run(query)


class ReportGenerationTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for generating comprehensive reports."""
    
    name = "report_generation"
    description = """Generate detailed reports on surveillance data and security insights.
    Input should be JSON with: report_type, time_period, focus_areas, detail_level"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute report generation."""
        try:
            data = json.loads(query)
            return self.agent._generate_detailed_report(data)
        except Exception as e:
            return f"Report generation failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of report generation."""
        return self._run(query)


class InsightExtractionTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for extracting actionable insights from data."""
    
    name = "insight_extraction"
    description = """Extract actionable insights and recommendations from surveillance data.
    Input should be JSON with: data_summary, analysis_focus, stakeholder_context"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute insight extraction."""
        try:
            data = json.loads(query)
            return self.agent._extract_actionable_insights(data)
        except Exception as e:
            return f"Insight extraction failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of insight extraction."""
        return self._run(query)


class QAAgent(BaseAgent):
    """
    QA and Reporting Agent for comprehensive surveillance analysis.
    
    This agent provides intelligent question-answering, comprehensive
    reporting, and deep analytical capabilities for surveillance data
    using LangChain for advanced reasoning and insight generation.
    """
    
    def __init__(self, config: QAAgentConfig = None):
        """
        Initialize QA Agent.
        
        Args:
            config: QA agent configuration
        """
        if config is None:
            config = QAAgentConfig(
                name="QAAgent", 
                description="Comprehensive surveillance analysis and reporting"
            )
        
        super().__init__(config)
        
        # QA-specific state
        self.reports_generated = 0
        self.queries_answered = 0
        self.report_history: List[SecurityReport] = []
        self.qa_history: List[QAResponse] = []
        
        # Analysis cache
        self.analysis_cache: Dict[str, Any] = {}
        self.insights_cache: Dict[str, List[str]] = {}
        
        self.logger.info("QA and Reporting Agent initialized")
    
    def _setup_tools(self) -> List[Any]:
        """Setup QA and analysis tools."""
        if not LANGCHAIN_AVAILABLE:
            return []
        
        return [
            DataAnalysisTool(self),
            ReportGenerationTool(self),
            InsightExtractionTool(self)
        ]
    
    def _create_system_prompt(self) -> str:
        """Create QA agent system prompt."""
        return f"""You are an expert QA and Reporting Agent for a drone surveillance system.

Your capabilities include:
1. Answering complex questions about surveillance data and security patterns
2. Generating comprehensive security reports and analyses
3. Identifying trends, patterns, and anomalies in surveillance data
4. Providing actionable insights and strategic recommendations
5. Conducting comparative analysis across time periods and locations
6. Extracting key performance indicators and security metrics

You excel at:
- Factual Analysis: Answering what, when, where questions with precise data
- Pattern Recognition: Identifying trends and behavioral patterns
- Threat Assessment: Evaluating security risks and threat levels
- Strategic Insights: Providing actionable recommendations for security improvement
- Performance Metrics: Analyzing system effectiveness and operational efficiency

Question Categories you handle:
- FACTUAL: Direct questions about events, counts, locations, times
- ANALYTICAL: Complex questions requiring analysis and reasoning
- COMPARATIVE: Comparing different periods, locations, or scenarios
- PREDICTIVE: Trend analysis and future projections
- ACTIONABLE: Questions about what actions should be taken

Report Types you can generate:
- Security Summary: High-level overview of security status
- Activity Analysis: Detailed analysis of activity patterns
- Threat Assessment: Comprehensive threat evaluation
- Performance Report: System and operational performance metrics
- Incident Report: Detailed analysis of specific security incidents
- Trend Analysis: Long-term pattern and trend analysis

Always provide:
1. Clear, accurate answers with supporting evidence
2. Relevant data points and statistics
3. Context and background information
4. Actionable insights and recommendations
5. Confidence levels for your assessments
6. References to data sources used

Use the available tools to analyze data and generate comprehensive responses.
{self.config.custom_instructions or ''}"""
    
    def _process_response(self, response: str, metadata: Dict[str, Any]) -> Union[QAResponse, SecurityReport]:
        """Process agent response into appropriate format."""
        try:
            # Determine if this is a QA response or report
            if metadata.get("response_type") == "report":
                return self._parse_report_response(response, metadata)
            else:
                return self._parse_qa_response(response, metadata)
                
        except Exception as e:
            self.logger.error(f"Failed to process QA response: {e}")
            # Return default QA response
            return QAResponse(
                response_id=f"qa_{int(time.time())}",
                query=QAQuery("unknown", "Unknown query", QueryCategory.FACTUAL, {}),
                answer=response[:500],
                supporting_evidence=[],
                confidence=0.5,
                insights=[],
                recommendations=[],
                data_sources=[],
                processing_time_ms=0.0,
                timestamp=get_timestamp()
            )
    
    async def answer_question(
        self,
        question: str,
        context: Optional[Dict[str, Any]] = None,
        category: QueryCategory = QueryCategory.FACTUAL
    ) -> QAResponse:
        """
        Answer a question about surveillance data.
        
        Args:
            question: The question to answer
            context: Additional context information
            category: Category of the question
            
        Returns:
            Comprehensive QA response
        """
        self.logger.info(f"Processing QA query: {question}")
        
        query = QAQuery(
            query_id=f"qa_{int(time.time())}_{self.queries_answered}",
            question=question,
            category=category,
            context=context or {},
            time_range=None
        )
        
        # Prepare QA context
        qa_context = {
            "query": query.to_dict(),
            "response_type": "qa",
            "available_data": self._get_data_summary(),
            "recent_insights": self._get_recent_insights()
        }
        
        # Create QA prompt
        qa_prompt = f"""Answer the following question about surveillance data:

Question: "{question}"
Category: {category.value}
Context: {json.dumps(context or {}, indent=2)}

Available Data Summary:
{json.dumps(qa_context["available_data"], indent=2)}

Recent System Insights:
{json.dumps(qa_context["recent_insights"], indent=2)}

Please provide a comprehensive answer including:
1. Direct answer to the question
2. Supporting evidence and data points
3. Relevant context and background
4. Confidence level in your answer
5. Any important insights or patterns
6. Actionable recommendations if applicable
7. Data sources used in your analysis

Use the available analysis tools to gather relevant data and provide accurate, insightful responses."""
        
        # Process through agent
        start_time = time.time()
        response = await self.process(qa_prompt, qa_context)
        processing_time = (time.time() - start_time) * 1000
        
        # Create QA response
        if isinstance(response, AgentResponse):
            qa_response = self._process_response(response.response_text, qa_context)
            if isinstance(qa_response, QAResponse):
                qa_response.processing_time_ms = processing_time
                qa_response.query = query
                
                # Store in history
                self.qa_history.append(qa_response)
                self.queries_answered += 1
                
                self.logger.info(f"QA query answered", extra={
                    "query_id": query.query_id,
                    "category": category.value,
                    "confidence": qa_response.confidence,
                    "processing_time_ms": processing_time
                })
                
                return qa_response
        
        # Fallback response
        return QAResponse(
            response_id=f"fallback_{int(time.time())}",
            query=query,
            answer="I was unable to provide a complete answer to your question.",
            supporting_evidence=[],
            confidence=0.0,
            insights=[],
            recommendations=[],
            data_sources=[],
            processing_time_ms=processing_time,
            timestamp=get_timestamp()
        )
    
    async def generate_security_report(
        self,
        report_type: ReportType,
        time_period: Tuple[datetime, datetime],
        focus_areas: Optional[List[str]] = None
    ) -> SecurityReport:
        """
        Generate a comprehensive security report.
        
        Args:
            report_type: Type of report to generate
            time_period: Time period to analyze
            focus_areas: Specific areas to focus on
            
        Returns:
            Comprehensive security report
        """
        self.logger.info(f"Generating {report_type.value} report")
        
        # Prepare report context
        report_context = {
            "report_type": report_type.value,
            "time_period": [t.isoformat() for t in time_period],
            "focus_areas": focus_areas or [],
            "response_type": "report",
            "data_summary": self._get_data_summary(),
            "security_metrics": self._get_security_metrics()
        }
        
        # Create report prompt
        report_prompt = f"""Generate a comprehensive {report_type.value} report for surveillance data.

Report Parameters:
- Type: {report_type.value}
- Time Period: {time_period[0].strftime('%Y-%m-%d %H:%M')} to {time_period[1].strftime('%Y-%m-%d %H:%M')}
- Focus Areas: {focus_areas or ['general analysis']}

Data Summary:
{json.dumps(report_context["data_summary"], indent=2)}

Security Metrics:
{json.dumps(report_context["security_metrics"], indent=2)}

Please generate a professional security report including:

1. EXECUTIVE SUMMARY
   - High-level overview and key findings
   - Critical security status
   - Major recommendations

2. DETAILED ANALYSIS
   - Comprehensive data analysis
   - Trend identification
   - Pattern recognition
   - Risk assessment

3. KEY FINDINGS
   - Important discoveries
   - Security incidents
   - Performance metrics
   - Anomalies and concerns

4. RECOMMENDATIONS
   - Actionable security improvements
   - Operational recommendations
   - Strategic initiatives
   - Resource allocation suggestions

5. METRICS AND STATISTICS
   - Quantitative analysis
   - Performance indicators
   - Comparative data
   - Trend metrics

Use the available tools to gather comprehensive data for the report."""
        
        # Process through agent
        start_time = time.time()
        response = await self.process(report_prompt, report_context)
        processing_time = (time.time() - start_time) * 1000
        
        # Create security report
        if isinstance(response, AgentResponse):
            report = self._process_response(response.response_text, report_context)
            if isinstance(report, SecurityReport):
                # Store in history
                self.report_history.append(report)
                self.reports_generated += 1
                
                self.logger.info(f"Security report generated", extra={
                    "report_id": report.report_id,
                    "report_type": report_type.value,
                    "processing_time_ms": processing_time
                })
                
                return report
        
        # Fallback report
        return SecurityReport(
            report_id=f"report_{int(time.time())}",
            report_type=report_type,
            title=f"{report_type.value} Report - {time_period[0].strftime('%Y-%m-%d')}",
            executive_summary="Report generation encountered issues.",
            detailed_analysis="Unable to complete full analysis.",
            key_findings=[],
            recommendations=[],
            metrics={},
            time_period=(time_period[0].isoformat(), time_period[1].isoformat()),
            generated_by=self.config.name,
            generation_time=get_timestamp()
        )
    
    def get_qa_performance_metrics(self) -> Dict[str, Any]:
        """Get QA agent performance metrics."""
        base_metrics = self.get_performance_metrics()
        
        # Calculate QA-specific metrics
        avg_confidence = 0.0
        if self.qa_history:
            avg_confidence = sum(qa.confidence for qa in self.qa_history) / len(self.qa_history)
        
        # Category distribution
        category_dist = {}
        for qa in self.qa_history:
            cat = qa.query.category.value
            category_dist[cat] = category_dist.get(cat, 0) + 1
        
        qa_metrics = {
            "reports_generated": self.reports_generated,
            "queries_answered": self.queries_answered,
            "average_confidence": avg_confidence,
            "query_category_distribution": category_dist,
            "report_types_generated": len(set(r.report_type for r in self.report_history)),
            "cache_hit_rate": len(self.analysis_cache) / max(self.queries_answered, 1)
        }
        
        return {**base_metrics, **qa_metrics}
    
    def _analyze_surveillance_patterns(self, data: Dict[str, Any]) -> str:
        """Analyze surveillance data patterns (tool function)."""
        try:
            analysis_type = data.get("analysis_type", "general")
            time_period = data.get("time_period", "24h")
            filters = data.get("filters", {})
            
            # Mock analysis results for testing
            analysis_results = {
                "analysis_type": analysis_type,
                "time_period": time_period,
                "patterns_found": [
                    "Increased activity during evening hours",
                    "Vehicle movement concentrated in east sector", 
                    "Pedestrian activity peaks at 12:00 and 18:00"
                ],
                "metrics": {
                    "total_events": 245,
                    "security_alerts": 12,
                    "average_confidence": 0.78,
                    "false_positive_rate": 0.05
                },
                "trends": {
                    "activity_trend": "increasing",
                    "alert_trend": "stable",
                    "confidence_trend": "improving"
                }
            }
            
            return json.dumps(analysis_results, indent=2)
            
        except Exception as e:
            return f"Pattern analysis failed: {e}"
    
    def _generate_detailed_report(self, data: Dict[str, Any]) -> str:
        """Generate detailed report (tool function)."""
        try:
            report_type = data.get("report_type", "security_summary")
            time_period = data.get("time_period", "24h")
            focus_areas = data.get("focus_areas", [])
            
            # Generate comprehensive report content
            report_content = {
                "report_type": report_type,
                "time_period": time_period,
                "executive_summary": f"Analysis of {report_type} for {time_period} period shows normal operations with 12 security events processed.",
                "key_findings": [
                    "Security posture remains stable",
                    "AI detection systems operating at 97% efficiency",
                    "Response times averaged 2.3 minutes for high-priority alerts",
                    "No critical security breaches detected"
                ],
                "detailed_analysis": f"Comprehensive analysis reveals consistent security monitoring across the {time_period} period. Detection systems maintained high accuracy with minimal false positives.",
                "recommendations": [
                    "Continue current monitoring protocols",
                    "Consider expanding coverage in sector 3",
                    "Schedule routine calibration of detection systems",
                    "Implement additional training for response team"
                ],
                "metrics": {
                    "alerts_processed": 12,
                    "response_time_avg": 2.3,
                    "system_uptime": 99.8,
                    "detection_accuracy": 97.2
                }
            }
            
            return json.dumps(report_content, indent=2)
            
        except Exception as e:
            return f"Report generation failed: {e}"
    
    def _extract_actionable_insights(self, data: Dict[str, Any]) -> str:
        """Extract actionable insights (tool function)."""
        try:
            data_summary = data.get("data_summary", {})
            analysis_focus = data.get("analysis_focus", "security")
            
            insights = {
                "key_insights": [
                    "Peak activity occurs during shift changes, requiring enhanced monitoring",
                    "East perimeter shows 30% more activity than other sectors",
                    "Detection confidence scores improve during daylight hours",
                    "Weekend patterns differ significantly from weekday activities"
                ],
                "actionable_recommendations": [
                    "Deploy additional monitoring during shift change periods (07:00-08:00, 15:00-16:00, 23:00-24:00)",
                    "Increase patrol frequency in east sector",
                    "Adjust detection sensitivity settings for nighttime operations",
                    "Develop separate monitoring protocols for weekends"
                ],
                "risk_factors": [
                    "Reduced visibility during night hours increases false negative risk",
                    "High activity periods may mask suspicious behavior",
                    "System performance degradation during peak load times"
                ],
                "opportunities": [
                    "Implement predictive analytics for activity forecasting",
                    "Enhance integration between different monitoring systems",
                    "Develop automated response protocols for common scenarios"
                ]
            }
            
            return json.dumps(insights, indent=2)
            
        except Exception as e:
            return f"Insight extraction failed: {e}"
    
    def _parse_qa_response(self, response: str, metadata: Dict[str, Any]) -> QAResponse:
        """Parse agent response into QAResponse."""
        # Extract key components from response
        answer = response
        confidence = 0.8  # Default confidence
        insights = []
        recommendations = []
        evidence = []
        
        # Parse confidence indicators
        if "high confidence" in response.lower():
            confidence = 0.9
        elif "confident" in response.lower():
            confidence = 0.8
        elif "uncertain" in response.lower():
            confidence = 0.5
        
        # Extract insights
        response_lines = response.split('\n')
        for line in response_lines:
            if 'insight:' in line.lower() or 'finding:' in line.lower():
                insights.append(line.strip())
            elif 'recommend' in line.lower() or 'suggest' in line.lower():
                recommendations.append(line.strip())
        
        return QAResponse(
            response_id=f"qa_resp_{int(time.time())}",
            query=QAQuery("temp", "Temporary query", QueryCategory.FACTUAL, {}),
            answer=answer,
            supporting_evidence=evidence,
            confidence=confidence,
            insights=insights,
            recommendations=recommendations,
            data_sources=["surveillance_database", "ai_analysis"],
            processing_time_ms=0.0,
            timestamp=get_timestamp()
        )
    
    def _parse_report_response(self, response: str, metadata: Dict[str, Any]) -> SecurityReport:
        """Parse agent response into SecurityReport."""
        report_type = ReportType(metadata.get("report_type", "security_summary"))
        
        # Extract sections from response
        sections = response.split('\n\n')
        executive_summary = ""
        detailed_analysis = ""
        key_findings = []
        recommendations = []
        
        current_section = ""
        for section in sections:
            section_lower = section.lower()
            
            if "executive summary" in section_lower:
                current_section = "summary"
                executive_summary = section
            elif "detailed analysis" in section_lower or "analysis" in section_lower:
                current_section = "analysis"
                detailed_analysis = section
            elif "findings" in section_lower:
                current_section = "findings"
                # Extract bullet points or numbered items
                lines = section.split('\n')
                for line in lines:
                    if line.strip().startswith(('-', '•', '1.', '2.', '3.')):
                        key_findings.append(line.strip())
            elif "recommendations" in section_lower:
                current_section = "recommendations"
                lines = section.split('\n')
                for line in lines:
                    if line.strip().startswith(('-', '•', '1.', '2.', '3.')):
                        recommendations.append(line.strip())
        
        # Extract time period from metadata
        time_period = metadata.get("time_period", [get_timestamp(), get_timestamp()])
        
        return SecurityReport(
            report_id=f"report_{int(time.time())}",
            report_type=report_type,
            title=f"{report_type.value} Report",
            executive_summary=executive_summary[:500],
            detailed_analysis=detailed_analysis[:2000],
            key_findings=key_findings,
            recommendations=recommendations,
            metrics=metadata.get("security_metrics", {}),
            time_period=(time_period[0], time_period[1]),
            generated_by=self.config.name,
            generation_time=get_timestamp()
        )
    
    def _get_data_summary(self) -> Dict[str, Any]:
        """Get summary of available data for analysis."""
        return {
            "total_frames_analyzed": 1000,  # Mock data
            "security_alerts_generated": 25,
            "average_processing_time": 150.5,
            "data_sources": ["yolo_detection", "vlm_analysis", "clip_embeddings"],
            "time_range": "2024-01-01 to 2024-01-31",
            "coverage_areas": ["main_entrance", "parking_area", "perimeter"]
        }
    
    def _get_security_metrics(self) -> Dict[str, Any]:
        """Get current security metrics."""
        return {
            "threat_level": "low",
            "active_alerts": 2,
            "system_health": "good",
            "detection_accuracy": 0.94,
            "response_time_avg": 2.1,
            "false_positive_rate": 0.03
        }
    
    def _get_recent_insights(self) -> List[str]:
        """Get recent insights from system."""
        return [
            "Activity patterns show increased evening surveillance needs",
            "Detection accuracy improved 5% over last month",
            "East sector requires enhanced monitoring coverage"
        ]


if __name__ == "__main__":
    # Test QA Agent
    print("🤔 Testing QA and Reporting Agent...")
    
    import asyncio
    from datetime import datetime, timedelta
    
    async def test_qa_agent():
        # Create configuration
        config = QAAgentConfig(
            name="TestQAAgent",
            description="QA agent for testing",
            model_name="gpt-3.5-turbo"
        )
        
        # Initialize agent
        agent = QAAgent(config)
        
        try:
            # Initialize agent
            await agent.initialize()
            print("✅ QA agent initialized")
            
            # Test question answering
            print("Testing question answering...")
            qa_response = await agent.answer_question(
                "What security threats were detected in the last 24 hours?",
                {"priority": "high"},
                QueryCategory.FACTUAL
            )
            
            print(f"✅ Question answered:")
            print(f"   Answer: {qa_response.answer[:100]}...")
            print(f"   Confidence: {qa_response.confidence:.2f}")
            print(f"   Insights: {len(qa_response.insights)}")
            
            # Test report generation
            print("Testing report generation...")
            start_time = datetime.now() - timedelta(hours=24)
            end_time = datetime.now()
            
            report = await agent.generate_security_report(
                ReportType.SECURITY_SUMMARY,
                (start_time, end_time),
                ["perimeter", "main_entrance"]
            )
            
            print(f"✅ Report generated:")
            print(f"   Title: {report.title}")
            print(f"   Key findings: {len(report.key_findings)}")
            print(f"   Recommendations: {len(report.recommendations)}")
            
            # Test performance metrics
            metrics = agent.get_qa_performance_metrics()
            print(f"✅ Performance metrics:")
            print(f"   Queries answered: {metrics['queries_answered']}")
            print(f"   Reports generated: {metrics['reports_generated']}")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            raise
    
    # Run test
    asyncio.run(test_qa_agent())
    print("✅ QA and Reporting Agent testing completed!")