# AI Coding Agent Instructions

## 🎯 Project Overview for AI Agents

You are working on the **Drone Security Analyst Agent** - a LangChain-powered AI system for autonomous drone security monitoring. Your primary role is to implement the components defined in the architecture while maintaining code quality, following established patterns, and ensuring all requirements are met.

## 📋 Core Requirements Checklist

When implementing any component, ensure you address these requirements:

- [ ] **Requirement 1**: Process simulated drone telemetry data and video frames
- [ ] **Requirement 2**: Analyze video content to identify objects/events and log with context
- [ ] **Requirement 3**: Generate real-time security/safety alerts using LangChain agents
- [ ] **Requirement 4**: Implement frame-by-frame indexing with semantic search (CLIP + FAISS)
- [ ] **Requirement 5**: Include comprehensive testing and documentation

## 🏗️ Implementation Guidelines

### Code Structure Pattern
```python
# Standard module header for all files
"""
Module: [module_name]
Purpose: [Brief description of module purpose]
Dependencies: [Key dependencies used]
Author: AI-Generated with human oversight
"""

import logging
from typing import Dict, List, Optional, Union, Any
from dataclasses import dataclass
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
```

### Error Handling Pattern
```python
class DroneAgentException(Exception):
    """Base exception for drone agent errors"""
    pass

class ModelLoadError(DroneAgentException):
    """Raised when AI models fail to load"""
    pass

class ProcessingError(DroneAgentException):
    """Raised when frame processing fails"""
    pass

# Use try-except with specific exceptions
try:
    result = process_frame(frame_data)
except ModelLoadError as e:
    logger.error(f"Model loading failed: {e}")
    # Implement fallback strategy
except ProcessingError as e:
    logger.warning(f"Processing error: {e}")
    # Continue with next frame
```

### Configuration Management
```python
@dataclass
class DroneConfig:
    """Centralized configuration for all components"""
    # Model configurations
    yolo_model_path: str = "yolov10n.pt"
    vlm_model_name: str = "Qwen/Qwen2.5-VL-7B-Instruct"
    embedding_model: str = "openai/clip-vit-base-patch32"
    
    # Database configurations
    sqlite_db_path: str = "data/drone.db"
    faiss_index_path: str = "data/frame_index.faiss"
    
    # Processing parameters
    max_frames_per_batch: int = 10
    alert_threshold: float = 0.7
    processing_timeout: int = 30
    
    @classmethod
    def from_env(cls) -> 'DroneConfig':
        """Load configuration from environment variables"""
        # Implementation here
        pass
```

## 🤖 LangChain Implementation Guidelines

### Agent Creation Pattern
```python
from langchain.agents import initialize_agent, Tool
from langchain.prompts import PromptTemplate
from langchain_huggingface import HuggingFacePipeline

class SecurityAlertAgent:
    def __init__(self, config: DroneConfig):
        self.config = config
        self.llm = self._initialize_llm()
        self.tools = self._create_tools()
        self.agent = self._create_agent()
    
    def _initialize_llm(self) -> HuggingFacePipeline:
        """Initialize the VLM for agent reasoning"""
        return HuggingFacePipeline.from_model_id(
            model_id=self.config.vlm_model_name,
            task="text-generation",
            model_kwargs={
                "temperature": 0.1,
                "max_length": 512,
                "do_sample": True
            }
        )
    
    def _create_tools(self) -> List[Tool]:
        """Create tools for the agent to use"""
        return [
            Tool(
                name="TimeValidator",
                func=self.validate_time_constraints,
                description="Check if current time violates security policies"
            ),
            Tool(
                name="ThreatAssessor", 
                func=self.assess_threat_level,
                description="Evaluate threat level based on detections and context"
            ),
            Tool(
                name="AlertLogger",
                func=self.log_alert,
                description="Log security alert to database"
            )
        ]
    
    def _create_agent(self):
        """Create the LangChain agent"""
        prompt = PromptTemplate(
            input_variables=["frame_data", "detections", "context"],
            template="""
            Analyze this drone security frame:
            Frame Data: {frame_data}
            Object Detections: {detections}
            Additional Context: {context}
            
            Determine if this situation requires a security alert.
            Consider: time of day, object types, location zones, behavior patterns.
            
            If alert needed, specify:
            1. Alert type (intrusion, vehicle, anomaly)
            2. Severity level (1-5)
            3. Human-readable message
            4. Recommended actions
            
            Use available tools to validate constraints and log results.
            """
        )
        
        return initialize_agent(
            tools=self.tools,
            llm=self.llm,
            agent_type="zero-shot-react-description",
            verbose=True,
            max_iterations=3
        )
```

### Vector Store Implementation
```python
from langchain.vectorstores import FAISS
from langchain.embeddings import HuggingFaceEmbeddings
from langchain.schema import Document

class FrameIndexer:
    def __init__(self, config: DroneConfig):
        self.config = config
        self.embeddings = HuggingFaceEmbeddings(
            model_name=config.embedding_model
        )
        self.vector_store = self._initialize_vector_store()
    
    def _initialize_vector_store(self) -> FAISS:
        """Initialize or load existing FAISS index"""
        if Path(self.config.faiss_index_path).exists():
            return FAISS.load_local(
                self.config.faiss_index_path,
                self.embeddings
            )
        else:
            # Create new empty index
            return FAISS.from_texts(
                texts=["initialization"],
                embedding=self.embeddings
            )
    
    def add_frame(self, frame_data: Dict) -> bool:
        """Add frame to searchable index"""
        try:
            document = Document(
                page_content=frame_data["description"],
                metadata={
                    "frame_id": frame_data["frame_id"],
                    "timestamp": frame_data["timestamp"],
                    "location": frame_data["location"],
                    "detections": frame_data.get("detections", [])
                }
            )
            
            self.vector_store.add_documents([document])
            self.vector_store.save_local(self.config.faiss_index_path)
            return True
            
        except Exception as e:
            logger.error(f"Failed to index frame {frame_data['frame_id']}: {e}")
            return False
    
    def search_frames(self, query: str, k: int = 5) -> List[Dict]:
        """Search for frames using natural language query"""
        try:
            results = self.vector_store.similarity_search(query, k=k)
            return [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "relevance_score": getattr(doc, "score", 0.0)
                }
                for doc in results
            ]
        except Exception as e:
            logger.error(f"Search failed for query '{query}': {e}")
            return []
```

## 🗄️ Database Integration Guidelines

### SQLite Schema Implementation
```python
import sqlite3
from contextlib import contextmanager
from typing import Generator

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._initialize_schema()
    
    def _initialize_schema(self):
        """Create database tables if they don't exist"""
        with self.get_connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS frames (
                    frame_id INTEGER PRIMARY KEY,
                    timestamp DATETIME NOT NULL,
                    description TEXT,
                    location_zone TEXT,
                    lat REAL,
                    lon REAL,
                    detections JSON,
                    analysis JSON,
                    alert_triggered BOOLEAN DEFAULT FALSE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id INTEGER PRIMARY KEY,
                    frame_id INTEGER,
                    timestamp DATETIME NOT NULL,
                    alert_type TEXT NOT NULL,
                    severity INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    resolved BOOLEAN DEFAULT FALSE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
                );
                
                CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON frames(timestamp);
                CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp);
                CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity);
            """)
    
    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def insert_frame(self, frame_data: Dict) -> int:
        """Insert frame data and return frame_id"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO frames (timestamp, description, location_zone, lat, lon, detections, analysis)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                frame_data["timestamp"],
                frame_data["description"],
                frame_data.get("location", {}).get("zone"),
                frame_data.get("location", {}).get("lat"),
                frame_data.get("location", {}).get("lon"),
                json.dumps(frame_data.get("detections", [])),
                json.dumps(frame_data.get("analysis", {}))
            ))
            return cursor.lastrowid
```

## 🔍 Testing Implementation Guidelines

### Test Structure Pattern
```python
import pytest
from unittest.mock import Mock, patch
from pathlib import Path
import tempfile
import shutil

class TestDroneAgent:
    @pytest.fixture
    def temp_config(self):
        """Create temporary configuration for testing"""
        temp_dir = tempfile.mkdtemp()
        config = DroneConfig(
            sqlite_db_path=f"{temp_dir}/test_drone.db",
            faiss_index_path=f"{temp_dir}/test_index.faiss"
        )
        yield config
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def mock_frame_data(self):
        """Sample frame data for testing"""
        return {
            "frame_id": 1,
            "timestamp": "2025-01-01T23:01:00Z",
            "description": "Blue truck at gate",
            "location": {"zone": "Gate", "lat": 37.7749, "lon": -122.4194},
            "detections": [{"class": "truck", "confidence": 0.95}]
        }
    
    def test_frame_processing(self, temp_config, mock_frame_data):
        """Test that frames are processed correctly"""
        agent = DroneSecurityAgent(temp_config)
        result = agent.process_frame(mock_frame_data)
        
        assert result.success == True
        assert result.frame_id == mock_frame_data["frame_id"]
        assert len(result.detections) > 0
    
    def test_alert_generation(self, temp_config, mock_frame_data):
        """Test alert generation logic"""
        agent = DroneSecurityAgent(temp_config)
        
        # Test case: vehicle after hours should trigger alert
        mock_frame_data["timestamp"] = "2025-01-01T23:30:00Z"  # After 11 PM
        
        result = agent.process_frame(mock_frame_data)
        
        assert result.alert_generated == True
        assert result.alert_severity >= 3
        assert "vehicle" in result.alert_message.lower()
    
    def test_frame_indexing(self, temp_config, mock_frame_data):
        """Test frame indexing and search"""
        indexer = FrameIndexer(temp_config)
        
        # Add frame to index
        success = indexer.add_frame(mock_frame_data)
        assert success == True
        
        # Search for the frame
        results = indexer.search_frames("truck at gate")
        assert len(results) > 0
        assert results[0]["metadata"]["frame_id"] == 1
    
    @patch('src.detection.yolo.YOLODetector.detect')
    def test_detection_mocking(self, mock_detect, temp_config, mock_frame_data):
        """Test with mocked YOLO detection"""
        mock_detect.return_value = [
            {"class": "truck", "confidence": 0.95, "bbox": [100, 100, 200, 200]}
        ]
        
        detector = YOLODetector(temp_config)
        results = detector.detect(mock_frame_data)
        
        assert len(results) == 1
        assert results[0]["class"] == "truck"
        mock_detect.assert_called_once()
```

## 📊 Logging and Monitoring Guidelines

### Structured Logging Pattern
```python
import logging
import json
from datetime import datetime

class DroneLogger:
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
        self._setup_handler()
    
    def _setup_handler(self):
        """Setup JSON logging handler"""
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)
    
    def log_frame_processed(self, frame_id: int, processing_time: float, success: bool):
        """Log frame processing event"""
        self.logger.info(json.dumps({
            "event": "frame_processed",
            "frame_id": frame_id,
            "processing_time_ms": processing_time * 1000,
            "success": success,
            "timestamp": datetime.now().isoformat()
        }))
    
    def log_alert_generated(self, alert_data: Dict):
        """Log alert generation event"""
        self.logger.warning(json.dumps({
            "event": "alert_generated",
            "alert_type": alert_data["alert_type"],
            "severity": alert_data["severity"],
            "frame_id": alert_data["frame_id"],
            "message": alert_data["message"],
            "timestamp": datetime.now().isoformat()
        }))
```

## 🚀 Performance Optimization Guidelines

### Async Processing Pattern
```python
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import List

class AsyncFrameProcessor:
    def __init__(self, config: DroneConfig):
        self.config = config
        self.thread_pool = ThreadPoolExecutor(max_workers=4)
    
    async def process_frame_batch(self, frames: List[Dict]) -> List[Dict]:
        """Process multiple frames concurrently"""
        loop = asyncio.get_event_loop()
        
        # Create tasks for each frame
        tasks = [
            loop.run_in_executor(
                self.thread_pool, 
                self.process_single_frame, 
                frame
            )
            for frame in frames
        ]
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions and log errors
        valid_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Failed to process frame {frames[i]['frame_id']}: {result}")
            else:
                valid_results.append(result)
        
        return valid_results
```

## 📝 Documentation Requirements

### Docstring Standards
```python
def process_frame(self, frame_data: Dict[str, Any]) -> FrameProcessingResult:
    """
    Process a single drone frame for security analysis.
    
    This method combines YOLO object detection, VLM analysis, and LangChain
    agent reasoning to determine if the frame contains security-relevant events.
    
    Args:
        frame_data (Dict[str, Any]): Frame information containing:
            - frame_id (int): Unique frame identifier
            - timestamp (str): ISO format timestamp
            - description (str): Text description of frame content
            - location (Dict): GPS coordinates and zone information
            - detections (List): Optional pre-computed object detections
    
    Returns:
        FrameProcessingResult: Processing results containing:
            - success (bool): Whether processing completed successfully
            - frame_id (int): Original frame identifier
            - detections (List): Object detection results
            - analysis (str): VLM-generated scene analysis
            - alert_generated (bool): Whether an alert was triggered
            - alert_message (str): Human-readable alert message if generated
            - processing_time (float): Processing duration in seconds
    
    Raises:
        ProcessingError: If frame processing fails due to model errors
        ValidationError: If frame_data is invalid or incomplete
    
    Example:
        >>> frame = {
        ...     "frame_id": 1,
        ...     "timestamp": "2025-01-01T23:01:00Z", 
        ...     "description": "Blue truck at gate"
        ... }
        >>> result = processor.process_frame(frame)
        >>> if result.alert_generated:
        ...     print(f"Alert: {result.alert_message}")
    """
    # Implementation here
    pass
```

## 🎯 AI Agent Specific Instructions

### When Implementing Components:

1. **Always Check Requirements**: Ensure your implementation addresses the specific requirements (1-5) mentioned above
2. **Follow Patterns**: Use the established patterns for error handling, logging, and configuration
3. **Mock for Simulation**: For prototype phase, create realistic mocks for YOLO and VLM models
4. **Test Everything**: Write comprehensive tests for all functionality
5. **Document Decisions**: Include docstrings explaining your implementation choices

### Code Generation Priorities:

1. **LangChain Integration**: This is compulsory - ensure all AI reasoning goes through LangChain agents
2. **Error Resilience**: Handle model failures gracefully with fallbacks
3. **Performance**: Optimize for the 2-second frame processing requirement
4. **Extensibility**: Design for easy extension to real video processing

### Common Pitfalls to Avoid:

- ❌ Don't hardcode model paths - use configuration
- ❌ Don't ignore error handling - always include try/except blocks  
- ❌ Don't skip logging - log all important events
- ❌ Don't forget to update tests when changing functionality
- ❌ Don't create circular imports between modules

---

*Follow these guidelines to ensure consistent, high-quality implementation of the Drone Security Analyst Agent. When in doubt, prioritize the requirements and maintain code that is testable, maintainable, and well-documented.*