#!/usr/bin/env python3
"""
Frame Indexing Agent for Drone Security Agent System.

This agent provides intelligent indexing, searching, and management of
surveillance data using LangChain for natural language queries and
advanced reasoning about surveillance footage and security events.
"""

import json
import time
import sqlite3
import asyncio
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime, timedelta
from pathlib import Path

# LangChain imports
try:
    from langchain.tools import BaseTool, tool
    from langchain.schema import ToolException
    from langchain.vectorstores import FAISS
    from langchain.embeddings.openai import OpenAIEmbeddings
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False

from ..config.constants import VISDRONE_CLASSES, SECURITY_ZONES
from ..utils.exceptions import AgentError, ValidationError, DatabaseError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp
from ..ai.detection_pipeline import PipelineResult
from ..ai.clip_embedder import CLIPEmbedder, SearchResult
from .base_agent import BaseAgent, AgentConfig, AgentResponse


class QueryType(Enum):
    """Types of indexing queries."""
    SEMANTIC_SEARCH = "semantic_search"
    TEMPORAL_SEARCH = "temporal_search"
    OBJECT_SEARCH = "object_search"
    LOCATION_SEARCH = "location_search"
    SIMILARITY_SEARCH = "similarity_search"
    COMPLEX_QUERY = "complex_query"


class IndexingMode(Enum):
    """Indexing operation modes."""
    REAL_TIME = "real_time"
    BATCH = "batch"
    SCHEDULED = "scheduled"
    ON_DEMAND = "on_demand"


@dataclass
class IndexingAgentConfig(AgentConfig):
    """Configuration for Frame Indexing Agent."""
    database_path: str = "data/surveillance_index.db"
    vector_index_path: str = "data/vector_index"
    max_search_results: int = 50
    similarity_threshold: float = 0.7
    enable_auto_tagging: bool = True
    retention_days: int = 90
    enable_smart_summarization: bool = True
    batch_size: int = 100
    
    def __post_init__(self):
        if not self.custom_instructions:
            self.custom_instructions = """You are an expert Frame Indexing Agent for a drone surveillance system.
            Your role is to intelligently index, search, and manage surveillance data.
            You excel at understanding natural language queries about surveillance footage
            and can find relevant information across temporal, spatial, and semantic dimensions."""


@dataclass
class IndexQuery:
    """Query for surveillance data indexing system."""
    query_id: str
    query_text: str
    query_type: QueryType
    filters: Dict[str, Any]
    time_range: Optional[Tuple[datetime, datetime]]
    location_range: Optional[Tuple[float, float, float]]  # lat, lon, radius_km
    confidence_threshold: float
    max_results: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['query_type'] = self.query_type.value
        if self.time_range:
            data['time_range'] = [t.isoformat() for t in self.time_range]
        return data


@dataclass
class IndexResult:
    """Result from surveillance data index query."""
    result_id: str
    relevance_score: float
    frame_id: str
    timestamp: str
    description: str
    location: Optional[Tuple[float, float]]
    detected_objects: List[str]
    security_tags: List[str]
    alert_level: str
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class IndexStats:
    """Statistics about the surveillance index."""
    total_frames: int
    indexed_frames: int
    total_objects: int
    unique_locations: int
    date_range: Tuple[str, str]
    most_common_objects: List[Tuple[str, int]]
    alert_distribution: Dict[str, int]
    storage_size_mb: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class DatabaseSearchTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for searching the surveillance database."""
    
    name = "database_search"
    description = """Search surveillance database by various criteria.
    Input should be JSON with: query_text, filters, time_range, max_results"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute database search."""
        try:
            data = json.loads(query)
            return self.agent._database_search(data)
        except Exception as e:
            return f"Database search failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of database search."""
        return self._run(query)


class SemanticSearchTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for semantic similarity search."""
    
    name = "semantic_search"
    description = """Perform semantic similarity search on surveillance data.
    Input should be JSON with: search_query, similarity_threshold, max_results"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute semantic search."""
        try:
            data = json.loads(query)
            return self.agent._semantic_search(data)
        except Exception as e:
            return f"Semantic search failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of semantic search."""
        return self._run(query)


class IndexAnalyticsTool(BaseTool if LANGCHAIN_AVAILABLE else object):
    """Tool for analyzing surveillance index data."""
    
    name = "index_analytics"
    description = """Analyze patterns and trends in surveillance data.
    Input should be JSON with: analysis_type, time_period, filters"""
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, query: str) -> str:
        """Execute index analytics."""
        try:
            data = json.loads(query)
            return self.agent._analyze_index_data(data)
        except Exception as e:
            return f"Index analytics failed: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """Async version of index analytics."""
        return self._run(query)


class FrameIndexingAgent(BaseAgent):
    """
    Frame Indexing Agent for intelligent surveillance data management.
    
    This agent provides comprehensive indexing, searching, and analysis
    capabilities for surveillance data using LangChain for natural
    language understanding and advanced reasoning.
    """
    
    def __init__(self, config: IndexingAgentConfig = None):
        """
        Initialize Frame Indexing Agent.
        
        Args:
            config: Indexing agent configuration
        """
        if config is None:
            config = IndexingAgentConfig(
                name="FrameIndexingAgent",
                description="Intelligent surveillance data indexing and search"
            )
        
        super().__init__(config)
        
        # Database and indexing
        self.database_path = Path(config.database_path)
        self.vector_index_path = Path(config.vector_index_path)
        self.clip_embedder: Optional[CLIPEmbedder] = None
        
        # Performance tracking
        self.frames_indexed = 0
        self.queries_processed = 0
        self.search_times: List[float] = []
        self.index_size_mb = 0.0
        
        # Initialize database
        self._initialize_database()
        
        self.logger.info("Frame Indexing Agent initialized")
    
    def _setup_tools(self) -> List[Any]:
        """Setup indexing and search tools."""
        if not LANGCHAIN_AVAILABLE:
            return []
        
        return [
            DatabaseSearchTool(self),
            SemanticSearchTool(self),
            IndexAnalyticsTool(self)
        ]
    
    def _create_system_prompt(self) -> str:
        """Create indexing agent system prompt."""
        return f"""You are an expert Frame Indexing Agent for a drone surveillance system.

Your capabilities include:
1. Intelligent indexing of surveillance frames with metadata
2. Natural language search across temporal, spatial, and semantic dimensions
3. Object-based queries (find all frames with vehicles, people, etc.)
4. Location-based searches (find activity near specific coordinates)
5. Temporal analysis (activity patterns over time)
6. Similarity matching (find frames similar to a reference)
7. Complex multi-criteria queries combining different search types

You have access to:
- Complete surveillance database with frame metadata
- Semantic vector embeddings for similarity search
- Object detection results from YOLO
- VLM analysis results for scene understanding
- GPS coordinates and temporal information
- Security alert classifications

Query types you can handle:
- "Find all suspicious activity near building entrance"
- "Show vehicle movements between 2-4 PM yesterday"
- "Find frames similar to the security breach incident"
- "What unusual activity happened during night hours?"
- "Analyze crowd patterns in the main plaza"

Always provide:
1. Relevant search results with confidence scores
2. Clear explanations of how you found the results
3. Suggestions for refining queries if needed
4. Context about patterns or trends you notice

Use the available tools to search the database and provide comprehensive answers.
{self.config.custom_instructions or ''}"""
    
    def _process_response(self, response: str, metadata: Dict[str, Any]) -> List[IndexResult]:
        """Process agent response into IndexResult list."""
        try:
            # Parse agent response for search results
            results = self._parse_search_response(response, metadata)
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to process indexing response: {e}")
            return []
    
    def _initialize_database(self) -> None:
        """Initialize surveillance database."""
        try:
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
            
            with sqlite3.connect(str(self.database_path)) as conn:
                cursor = conn.cursor()
                
                # Create frames table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS surveillance_frames (
                        frame_id TEXT PRIMARY KEY,
                        timestamp TEXT NOT NULL,
                        description TEXT,
                        alert_level TEXT,
                        confidence REAL,
                        latitude REAL,
                        longitude REAL,
                        altitude REAL,
                        weather TEXT,
                        time_of_day TEXT,
                        processing_time_ms REAL,
                        metadata_json TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create objects table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS detected_objects (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        frame_id TEXT,
                        object_class TEXT,
                        confidence REAL,
                        bbox_x REAL,
                        bbox_y REAL,
                        bbox_width REAL,
                        bbox_height REAL,
                        attributes_json TEXT,
                        FOREIGN KEY (frame_id) REFERENCES surveillance_frames (frame_id)
                    )
                """)
                
                # Create tags table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS frame_tags (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        frame_id TEXT,
                        tag TEXT,
                        confidence REAL,
                        source TEXT,
                        FOREIGN KEY (frame_id) REFERENCES surveillance_frames (frame_id)
                    )
                """)
                
                # Create indexes for performance
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON surveillance_frames (timestamp)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_location ON surveillance_frames (latitude, longitude)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_alert_level ON surveillance_frames (alert_level)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_objects_class ON detected_objects (object_class)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tags_tag ON frame_tags (tag)")
                
                conn.commit()
                
            self.logger.info("Surveillance database initialized")
            
        except Exception as e:
            raise DatabaseError(f"Failed to initialize surveillance database: {e}")
    
    async def index_frame(self, pipeline_result: PipelineResult) -> bool:
        """
        Index a frame from AI pipeline results.
        
        Args:
            pipeline_result: Result from AI detection pipeline
            
        Returns:
            True if indexing successful
        """
        try:
            self.logger.info(f"Indexing frame: {pipeline_result.image_id}")
            
            # Extract frame information
            frame_data = {
                "frame_id": pipeline_result.image_id,
                "timestamp": pipeline_result.timestamp,
                "alert_level": pipeline_result.security_alert_level,
                "confidence": pipeline_result.combined_confidence,
                "processing_time_ms": pipeline_result.total_processing_time_ms
            }
            
            # Add VLM description if available
            if pipeline_result.vlm_result:
                frame_data["description"] = pipeline_result.vlm_result.description
                
                # Extract location information
                if hasattr(pipeline_result.vlm_result, 'scene_context'):
                    context = pipeline_result.vlm_result.scene_context
                    frame_data["weather"] = context.get("weather")
                    frame_data["time_of_day"] = context.get("time_of_day")
            
            # Store in database
            with sqlite3.connect(str(self.database_path)) as conn:
                cursor = conn.cursor()
                
                # Insert frame record
                cursor.execute("""
                    INSERT OR REPLACE INTO surveillance_frames
                    (frame_id, timestamp, description, alert_level, confidence, 
                     processing_time_ms, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    frame_data["frame_id"],
                    frame_data["timestamp"], 
                    frame_data.get("description", ""),
                    frame_data["alert_level"],
                    frame_data["confidence"],
                    frame_data["processing_time_ms"],
                    json.dumps(pipeline_result.to_dict())
                ))
                
                # Index detected objects
                if pipeline_result.detection_result:
                    for detection in pipeline_result.detection_result.detections:
                        cursor.execute("""
                            INSERT INTO detected_objects
                            (frame_id, object_class, confidence, bbox_x, bbox_y, bbox_width, bbox_height)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        """, (
                            pipeline_result.image_id,
                            detection.class_name,
                            detection.confidence,
                            detection.bbox[0], detection.bbox[1],
                            detection.bbox[2] - detection.bbox[0],
                            detection.bbox[3] - detection.bbox[1]
                        ))
                
                # Add automatic tags
                if self.config.enable_auto_tagging:
                    tags = self._generate_auto_tags(pipeline_result)
                    for tag, confidence in tags.items():
                        cursor.execute("""
                            INSERT INTO frame_tags (frame_id, tag, confidence, source)
                            VALUES (?, ?, ?, ?)
                        """, (pipeline_result.image_id, tag, confidence, "auto_tagger"))
                
                conn.commit()
            
            # Update CLIP index if available
            if self.clip_embedder and pipeline_result.embedding_result:
                self.clip_embedder.add_to_index(pipeline_result.embedding_result)
            
            self.frames_indexed += 1
            
            self.logger.info(f"Frame indexed successfully: {pipeline_result.image_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to index frame {pipeline_result.image_id}: {e}")
            return False
    
    async def search_surveillance_data(
        self,
        query_text: str,
        query_type: QueryType = QueryType.SEMANTIC_SEARCH,
        filters: Optional[Dict[str, Any]] = None,
        max_results: int = 20
    ) -> List[IndexResult]:
        """
        Search surveillance data using natural language query.
        
        Args:
            query_text: Natural language search query
            query_type: Type of search to perform
            filters: Additional search filters
            max_results: Maximum number of results
            
        Returns:
            List of search results
        """
        self.logger.info(f"Processing search query: {query_text}")
        
        search_context = {
            "query_text": query_text,
            "query_type": query_type.value,
            "filters": filters or {},
            "max_results": max_results,
            "available_data": self._get_index_summary()
        }
        
        # Create search prompt
        search_prompt = f"""Search the surveillance database for: "{query_text}"

Query Type: {query_type.value}
Filters: {json.dumps(filters or {}, indent=2)}
Max Results: {max_results}

Available Data Summary:
{json.dumps(search_context["available_data"], indent=2)}

Please search the database and provide relevant results. Consider:
1. The specific query intent and context
2. Temporal aspects if mentioned (time ranges, dates)
3. Spatial aspects if mentioned (locations, areas)
4. Object types and security relevance
5. Alert levels and threat assessment

Use the available search tools to find the most relevant surveillance data.
Provide clear explanations of why results are relevant to the query."""
        
        # Process search through agent
        start_time = time.time()
        response = await self.process(search_prompt, search_context)
        search_time = (time.time() - start_time) * 1000
        
        self.search_times.append(search_time)
        self.queries_processed += 1
        
        # Extract search results
        if isinstance(response, AgentResponse):
            results = self._process_response(response.response_text, search_context)
            
            self.logger.info(f"Search completed", extra={
                "query": query_text,
                "results_count": len(results),
                "search_time_ms": search_time
            })
            
            return results
        
        return []
    
    def get_index_statistics(self) -> IndexStats:
        """Get surveillance index statistics."""
        try:
            with sqlite3.connect(str(self.database_path)) as conn:
                cursor = conn.cursor()
                
                # Total frames
                cursor.execute("SELECT COUNT(*) FROM surveillance_frames")
                total_frames = cursor.fetchone()[0]
                
                # Total objects
                cursor.execute("SELECT COUNT(*) FROM detected_objects")
                total_objects = cursor.fetchone()[0]
                
                # Date range
                cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM surveillance_frames")
                date_range = cursor.fetchone()
                
                # Most common objects
                cursor.execute("""
                    SELECT object_class, COUNT(*) as count
                    FROM detected_objects
                    GROUP BY object_class
                    ORDER BY count DESC
                    LIMIT 10
                """)
                common_objects = cursor.fetchall()
                
                # Alert distribution
                cursor.execute("""
                    SELECT alert_level, COUNT(*) as count
                    FROM surveillance_frames
                    GROUP BY alert_level
                """)
                alert_dist = dict(cursor.fetchall())
                
                # Unique locations (approximate)
                cursor.execute("SELECT COUNT(DISTINCT ROUND(latitude, 3), ROUND(longitude, 3)) FROM surveillance_frames WHERE latitude IS NOT NULL")
                unique_locations = cursor.fetchone()[0]
                
                # Estimate storage size
                storage_size = self.database_path.stat().st_size / (1024 * 1024) if self.database_path.exists() else 0.0
                
                return IndexStats(
                    total_frames=total_frames,
                    indexed_frames=total_frames,
                    total_objects=total_objects,
                    unique_locations=unique_locations,
                    date_range=date_range if date_range[0] else ("", ""),
                    most_common_objects=common_objects,
                    alert_distribution=alert_dist,
                    storage_size_mb=storage_size
                )
                
        except Exception as e:
            self.logger.error(f"Failed to get index statistics: {e}")
            return IndexStats(0, 0, 0, 0, ("", ""), [], {}, 0.0)
    
    def get_indexing_performance(self) -> Dict[str, Any]:
        """Get indexing agent performance metrics."""
        base_metrics = self.get_performance_metrics()
        
        indexing_metrics = {
            "frames_indexed": self.frames_indexed,
            "queries_processed": self.queries_processed,
            "average_search_time_ms": sum(self.search_times) / len(self.search_times) if self.search_times else 0,
            "index_size_mb": self.index_size_mb,
            "database_path": str(self.database_path)
        }
        
        return {**base_metrics, **indexing_metrics}
    
    def _database_search(self, data: Dict[str, Any]) -> str:
        """Perform database search (tool function)."""
        try:
            query_text = data.get("query_text", "")
            filters = data.get("filters", {})
            max_results = data.get("max_results", 20)
            
            with sqlite3.connect(str(self.database_path)) as conn:
                cursor = conn.cursor()
                
                # Build SQL query based on filters
                sql_conditions = []
                params = []
                
                if "alert_level" in filters:
                    sql_conditions.append("alert_level = ?")
                    params.append(filters["alert_level"])
                
                if "time_range" in filters:
                    sql_conditions.append("timestamp BETWEEN ? AND ?")
                    params.extend(filters["time_range"])
                
                if "min_confidence" in filters:
                    sql_conditions.append("confidence >= ?")
                    params.append(filters["min_confidence"])
                
                # Base query
                base_query = """
                    SELECT frame_id, timestamp, description, alert_level, confidence, 
                           latitude, longitude, metadata_json
                    FROM surveillance_frames
                """
                
                if sql_conditions:
                    base_query += " WHERE " + " AND ".join(sql_conditions)
                
                base_query += " ORDER BY timestamp DESC LIMIT ?"
                params.append(max_results)
                
                cursor.execute(base_query, params)
                results = cursor.fetchall()
                
                # Format results
                search_results = []
                for row in results:
                    result = {
                        "frame_id": row[0],
                        "timestamp": row[1],
                        "description": row[2] or "",
                        "alert_level": row[3],
                        "confidence": row[4],
                        "location": (row[5], row[6]) if row[5] and row[6] else None,
                        "relevance_score": 0.8  # Default relevance for database matches
                    }
                    search_results.append(result)
                
                return json.dumps({
                    "results": search_results,
                    "total_found": len(search_results),
                    "query_info": f"Database search for filters: {filters}"
                })
                
        except Exception as e:
            return f"Database search error: {e}"
    
    def _semantic_search(self, data: Dict[str, Any]) -> str:
        """Perform semantic search (tool function)."""
        try:
            search_query = data.get("search_query", "")
            similarity_threshold = data.get("similarity_threshold", 0.7)
            max_results = data.get("max_results", 20)
            
            # Use CLIP embedder if available
            if self.clip_embedder:
                search_results = self.clip_embedder.search(
                    search_query,
                    top_k=max_results,
                    similarity_threshold=similarity_threshold
                )
                
                results = []
                for result in search_results:
                    results.append({
                        "frame_id": result.embedding_id,
                        "similarity_score": result.similarity_score,
                        "description": result.input_data,
                        "metadata": result.metadata,
                        "timestamp": result.timestamp
                    })
                
                return json.dumps({
                    "results": results,
                    "search_query": search_query,
                    "similarity_threshold": similarity_threshold
                })
            else:
                return json.dumps({
                    "results": [],
                    "error": "Semantic search not available - CLIP embedder not initialized"
                })
                
        except Exception as e:
            return f"Semantic search error: {e}"
    
    def _analyze_index_data(self, data: Dict[str, Any]) -> str:
        """Analyze index data for patterns (tool function)."""
        try:
            analysis_type = data.get("analysis_type", "overview")
            time_period = data.get("time_period", "24h")
            
            with sqlite3.connect(str(self.database_path)) as conn:
                cursor = conn.cursor()
                
                analysis_results = {}
                
                if analysis_type in ["overview", "activity_patterns"]:
                    # Activity patterns by hour
                    cursor.execute("""
                        SELECT strftime('%H', timestamp) as hour, COUNT(*) as count
                        FROM surveillance_frames
                        WHERE datetime(timestamp) > datetime('now', '-1 day')
                        GROUP BY hour
                        ORDER BY hour
                    """)
                    hourly_activity = cursor.fetchall()
                    analysis_results["hourly_activity"] = hourly_activity
                
                if analysis_type in ["overview", "threat_analysis"]:
                    # Threat level distribution
                    cursor.execute("""
                        SELECT alert_level, COUNT(*) as count
                        FROM surveillance_frames
                        GROUP BY alert_level
                    """)
                    threat_distribution = cursor.fetchall()
                    analysis_results["threat_distribution"] = threat_distribution
                
                if analysis_type in ["overview", "object_analysis"]:
                    # Most detected objects
                    cursor.execute("""
                        SELECT o.object_class, COUNT(*) as count, AVG(o.confidence) as avg_confidence
                        FROM detected_objects o
                        JOIN surveillance_frames f ON o.frame_id = f.frame_id
                        WHERE datetime(f.timestamp) > datetime('now', '-1 day')
                        GROUP BY o.object_class
                        ORDER BY count DESC
                        LIMIT 10
                    """)
                    object_stats = cursor.fetchall()
                    analysis_results["top_objects"] = object_stats
                
                return json.dumps({
                    "analysis_type": analysis_type,
                    "time_period": time_period,
                    "results": analysis_results,
                    "summary": f"Analysis completed for {analysis_type} over {time_period}"
                })
                
        except Exception as e:
            return f"Index analysis error: {e}"
    
    def _generate_auto_tags(self, pipeline_result: PipelineResult) -> Dict[str, float]:
        """Generate automatic tags for a frame."""
        tags = {}
        
        # Alert level tags
        if pipeline_result.security_alert_level != "none":
            tags[f"alert_{pipeline_result.security_alert_level}"] = 0.9
        
        # Object-based tags
        if pipeline_result.detection_result:
            object_counts = {}
            for detection in pipeline_result.detection_result.detections:
                class_name = detection.class_name
                object_counts[class_name] = object_counts.get(class_name, 0) + 1
            
            for obj_class, count in object_counts.items():
                if count > 1:
                    tags[f"multiple_{obj_class}"] = 0.8
                tags[f"contains_{obj_class}"] = 0.7
        
        # VLM-based tags
        if pipeline_result.vlm_result and pipeline_result.vlm_result.security_analysis:
            for activity in pipeline_result.vlm_result.security_analysis.suspicious_activities:
                tag = activity.lower().replace(" ", "_")
                tags[tag] = 0.8
        
        # Confidence-based tags
        if pipeline_result.combined_confidence > 0.8:
            tags["high_confidence"] = 0.9
        elif pipeline_result.combined_confidence < 0.5:
            tags["low_confidence"] = 0.7
        
        return tags
    
    def _parse_search_response(self, response: str, metadata: Dict[str, Any]) -> List[IndexResult]:
        """Parse agent response into IndexResult objects."""
        results = []
        
        try:
            # Look for structured data in response
            lines = response.split('\n')
            current_result = None
            
            for line in lines:
                line = line.strip()
                
                # Look for frame IDs
                if 'frame_' in line.lower() or 'image_' in line.lower():
                    if current_result:
                        results.append(current_result)
                    
                    current_result = IndexResult(
                        result_id=f"result_{len(results)}",
                        relevance_score=0.8,
                        frame_id=line.split()[-1] if line.split() else f"frame_{len(results)}",
                        timestamp=get_timestamp(),
                        description=line,
                        location=None,
                        detected_objects=[],
                        security_tags=[],
                        alert_level="unknown",
                        metadata=metadata
                    )
                
                # Extract additional information
                elif current_result:
                    if any(word in line.lower() for word in ['person', 'vehicle', 'object']):
                        objects = [word for word in ['person', 'vehicle', 'car', 'truck'] if word in line.lower()]
                        current_result.detected_objects.extend(objects)
                    
                    if any(word in line.lower() for word in ['suspicious', 'alert', 'threat']):
                        current_result.security_tags.append('security_relevant')
                        current_result.alert_level = 'medium'
            
            # Add last result
            if current_result:
                results.append(current_result)
            
            # If no structured results found, create a general result
            if not results:
                results.append(IndexResult(
                    result_id="general_result",
                    relevance_score=0.6,
                    frame_id="unknown",
                    timestamp=get_timestamp(),
                    description=response[:200],
                    location=None,
                    detected_objects=[],
                    security_tags=[],
                    alert_level="unknown",
                    metadata=metadata
                ))
            
        except Exception as e:
            self.logger.warning(f"Failed to parse search response: {e}")
        
        return results
    
    def _get_index_summary(self) -> Dict[str, Any]:
        """Get summary of available index data."""
        try:
            stats = self.get_index_statistics()
            
            return {
                "total_frames": stats.total_frames,
                "date_range": stats.date_range,
                "alert_levels": list(stats.alert_distribution.keys()),
                "common_objects": [obj[0] for obj in stats.most_common_objects[:5]]
            }
        except Exception:
            return {"total_frames": 0, "status": "unavailable"}


if __name__ == "__main__":
    # Test Frame Indexing Agent
    print("🗂️ Testing Frame Indexing Agent...")
    
    import asyncio
    from ..ai.detection_pipeline import PipelineResult
    
    async def test_indexing_agent():
        # Create configuration
        config = IndexingAgentConfig(
            name="TestIndexingAgent",
            description="Indexing agent for testing",
            database_path="test_surveillance.db"
        )
        
        # Initialize agent
        agent = FrameIndexingAgent(config)
        
        try:
            # Initialize agent
            await agent.initialize()
            print("✅ Indexing agent initialized")
            
            # Test search
            print("Testing surveillance data search...")
            results = await agent.search_surveillance_data(
                "Find suspicious activity",
                QueryType.SEMANTIC_SEARCH,
                max_results=10
            )
            
            print(f"✅ Search completed:")
            print(f"   Results found: {len(results)}")
            
            # Test statistics
            stats = agent.get_index_statistics()
            print(f"✅ Index statistics:")
            print(f"   Total frames: {stats.total_frames}")
            print(f"   Total objects: {stats.total_objects}")
            
            # Test performance metrics
            performance = agent.get_indexing_performance()
            print(f"✅ Performance metrics:")
            print(f"   Queries processed: {performance['queries_processed']}")
            print(f"   Frames indexed: {performance['frames_indexed']}")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            raise
    
    # Run test
    asyncio.run(test_indexing_agent())
    print("✅ Frame Indexing Agent testing completed!")