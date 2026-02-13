# System Architecture & Design

## 🏗️ High-Level Architecture

```mermaid
graph TB
    subgraph "Data Ingestion Layer"
        A[Simulated Video Frames] --> B[Frame Parser]
        C[Telemetry Data] --> D[Telemetry Parser]
    end
    
    subgraph "AI Processing Layer"
        B --> E[YOLOv10 Detection]
        B --> F[Qwen2.5-VL Analysis]
        E --> G[LangChain Alert Agent]
        F --> G
        D --> G
    end
    
    subgraph "Storage & Indexing Layer"
        G --> H[SQLite Database]
        F --> I[CLIP Embeddings]
        I --> J[FAISS Vector Store]
    end
    
    subgraph "Output Layer"
        H --> K[Real-time Alerts]
        J --> L[Semantic Search]
        H --> M[Event Logs]
    end
```

## 🔄 Data Pipeline Architecture

### Stage 1: Data Ingestion
```python
# Simulated frame structure
frame_data = {
    "frame_id": 1,
    "timestamp": "2025-01-01T23:01:00Z",
    "description": "Blue truck approaching gate",
    "location": {"lat": 37.7749, "lon": -122.4194, "zone": "Gate"},
    "telemetry": {
        "drone_altitude": 50.0,
        "camera_angle": -45,
        "weather": "clear",
        "visibility": "high"
    }
}
```

**Components**:
- **Frame Parser**: Converts text descriptions to structured data
- **Telemetry Parser**: Processes GPS, sensor, and environmental data
- **Data Validator**: Ensures data integrity and completeness

### Stage 2: AI Analysis Pipeline
```mermaid
sequenceDiagram
    participant F as Frame Input
    participant Y as YOLOv10
    participant Q as Qwen2.5-VL
    participant L as LangChain Agent
    participant D as Database
    
    F->>Y: Raw frame data
    Y->>Y: Object detection
    F->>Q: Frame + context
    Q->>Q: Generate description
    Y->>L: Detection results
    Q->>L: Frame analysis
    L->>L: Alert reasoning
    L->>D: Store results
```

**Processing Flow**:
1. **Object Detection**: YOLOv10 identifies objects and bounding boxes
2. **Context Analysis**: Qwen2.5-VL generates detailed scene descriptions
3. **Alert Reasoning**: LangChain agent evaluates security implications
4. **Data Persistence**: Results stored in SQLite with metadata

### Stage 3: Indexing & Storage
```python
# Database schema
CREATE TABLE frames (
    frame_id INTEGER PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    description TEXT,
    location_zone TEXT,
    lat REAL,
    lon REAL,
    detections JSON,        -- YOLOv10 results
    analysis JSON,          -- Qwen2.5-VL output
    embedding_vector BLOB,  -- CLIP embeddings
    alert_triggered BOOLEAN DEFAULT FALSE
);

CREATE TABLE alerts (
    alert_id INTEGER PRIMARY KEY,
    frame_id INTEGER,
    timestamp DATETIME,
    alert_type TEXT,        -- "intrusion", "vehicle", "anomaly"
    severity INTEGER,       -- 1-5 scale
    message TEXT,
    resolved BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
);
```

## 🤖 LangChain Agent Architecture

### Alert Generation Agent
```python
class SecurityAlertAgent:
    def __init__(self):
        self.llm = HuggingFacePipeline.from_model_id(
            model_id="Qwen/Qwen2.5-VL-7B-Instruct",
            task="text-generation"
        )
        
        self.tools = [
            TimeTool(),          # Check time constraints
            LocationTool(),      # Validate location zones  
            ThreatAssessment(),  # Evaluate threat level
            AlertLogger()        # Log alerts to database
        ]
        
        self.agent = initialize_agent(
            tools=self.tools,
            llm=self.llm,
            agent_type="zero-shot-react-description"
        )
```

**Agent Workflow**:
1. **Context Assembly**: Combine YOLO detections, VLM analysis, and telemetry
2. **Rule Evaluation**: Apply security rules (time-based, location-based, object-based)
3. **Threat Assessment**: Calculate risk score based on multiple factors
4. **Alert Generation**: Create human-readable alert messages
5. **Action Logging**: Record decisions and reasoning chain

### Indexing Agent
```python
class FrameIndexingAgent:
    def __init__(self):
        self.embeddings = HuggingFaceEmbeddings(
            model_name="openai/clip-vit-large-patch14"
        )
        
        self.vector_store = FAISS.from_texts(
            texts=[],
            embedding=self.embeddings
        )
    
    def index_frame(self, frame_data):
        # Generate CLIP embeddings
        # Store in FAISS with metadata
        # Update SQLite with embedding reference
```

## 🔍 Search & Retrieval System

### Semantic Search Architecture
```python
class SemanticSearchEngine:
    def search_frames(self, query: str, k: int = 5):
        """
        Multi-stage search combining:
        1. FAISS vector similarity
        2. SQLite metadata filtering
        3. Temporal relevance scoring
        """
        # Stage 1: Vector similarity
        similar_docs = self.vector_store.similarity_search(query, k=k*2)
        
        # Stage 2: Metadata filtering
        filtered_results = self.apply_filters(similar_docs)
        
        # Stage 3: Relevance re-ranking
        ranked_results = self.rank_by_relevance(filtered_results, query)
        
        return ranked_results[:k]
```

**Search Capabilities**:
- **Natural Language**: "Find vehicles near the gate after midnight"
- **Object-Based**: "Show frames with people in restricted zones"
- **Temporal**: "Events from last 24 hours with high threat score"
- **Spatial**: "Activity within 100m of building entrance"

## 📊 Real-Time Processing Architecture

### Event-Driven Pipeline
```python
class DroneSecurityPipeline:
    def __init__(self):
        self.frame_queue = Queue(maxsize=100)
        self.alert_subscribers = []
        self.processing_thread = Thread(target=self.process_frames)
        
    def process_frame(self, frame_data):
        # Async processing pipeline
        detection_task = asyncio.create_task(
            self.yolo_detector.detect(frame_data)
        )
        
        analysis_task = asyncio.create_task(
            self.vlm_analyzer.analyze(frame_data)
        )
        
        # Wait for both AI models
        detections = await detection_task
        analysis = await analysis_task
        
        # LangChain agent evaluation
        alert_decision = await self.alert_agent.evaluate({
            "frame": frame_data,
            "detections": detections,
            "analysis": analysis
        })
        
        # Store and notify
        self.store_results(frame_data, detections, analysis, alert_decision)
        if alert_decision.should_alert:
            self.broadcast_alert(alert_decision)
```

### Performance Optimization
- **Async Processing**: Parallel YOLO and VLM inference
- **Connection Pooling**: Efficient database connections
- **Caching**: LRU cache for frequent queries
- **Batch Processing**: Group operations for efficiency

## 🔐 Security Architecture

### Data Flow Security
```python
class SecurityManager:
    def __init__(self):
        self.encryption_key = self.load_encryption_key()
        self.access_control = AccessControlManager()
        
    def encrypt_sensitive_data(self, frame_data):
        # Encrypt location coordinates and descriptions
        sensitive_fields = ["lat", "lon", "description"]
        for field in sensitive_fields:
            if field in frame_data:
                frame_data[field] = self.encrypt(frame_data[field])
        return frame_data
```

**Security Measures**:
- **Data Encryption**: AES-256 encryption for sensitive frame data
- **Access Logging**: Complete audit trail of all operations
- **Input Validation**: Sanitization of all external inputs
- **Model Security**: Local inference prevents data leakage

## 📈 Scalability Architecture

### Horizontal Scaling Design
```python
class ScalableProcessor:
    def __init__(self):
        self.worker_pool = ProcessPoolExecutor(max_workers=cpu_count())
        self.frame_distributor = FrameDistributor()
        
    def scale_processing(self, frame_batch):
        # Distribute frames across worker processes
        futures = []
        for frame in frame_batch:
            future = self.worker_pool.submit(
                self.process_single_frame, frame
            )
            futures.append(future)
        
        # Collect results
        results = [future.result() for future in futures]
        return results
```

**Scaling Strategies**:
- **Multi-Processing**: CPU-bound tasks across cores
- **Model Sharding**: Distribute VLM inference across GPUs
- **Database Partitioning**: Time-based frame storage partitioning
- **Caching Layers**: Redis for frequently accessed data

## 🧪 Testing Architecture

### Multi-Layer Testing Strategy
```python
class TestArchitecture:
    def test_unit_components(self):
        # Test individual components
        assert self.yolo_detector.detect(mock_frame) == expected_result
        assert self.vlm_analyzer.analyze(mock_frame) == expected_analysis
        
    def test_integration_pipeline(self):
        # Test full pipeline with mock data
        result = self.pipeline.process_frame(mock_frame_data)
        assert result.alert_generated == True
        assert result.indexed_successfully == True
        
    def test_performance_benchmarks(self):
        # Verify response time requirements
        start_time = time.time()
        self.pipeline.process_frame(mock_frame)
        processing_time = time.time() - start_time
        assert processing_time < 2.0  # Must process within 2 seconds
```

## 🔄 Error Handling & Recovery

### Fault Tolerance Architecture
```python
class FaultTolerantProcessor:
    def __init__(self):
        self.retry_policy = ExponentialBackoff(max_retries=3)
        self.circuit_breaker = CircuitBreaker()
        
    def process_with_fallback(self, frame_data):
        try:
            return self.primary_processor.process(frame_data)
        except ModelException as e:
            # Fallback to simpler processing
            return self.fallback_processor.process(frame_data)
        except DatabaseException as e:
            # Queue for later processing
            self.failure_queue.put(frame_data)
            raise e
```

**Recovery Strategies**:
- **Model Fallbacks**: BLIP-2 if Qwen2.5-VL fails
- **Graceful Degradation**: Continue with reduced functionality
- **Data Recovery**: Transaction rollback and replay mechanisms
- **Health Monitoring**: Automatic system health checks

## 📋 System Configuration

### Environment-Specific Configurations
```yaml
# config/development.yaml
processing:
  batch_size: 5
  max_concurrent_frames: 10
  timeout_seconds: 30

models:
  yolo_model: "yolov10n"  # Lightweight for development
  vlm_model: "Qwen/Qwen2.5-VL-7B-Instruct"
  embedding_model: "openai/clip-vit-base-patch32"

database:
  sqlite_path: "data/dev_drone.db"
  faiss_index_path: "data/dev_index.faiss"

# config/production.yaml
processing:
  batch_size: 20
  max_concurrent_frames: 50
  timeout_seconds: 10

models:
  yolo_model: "yolov10s"  # More accurate for production
  vlm_model: "Qwen/Qwen2.5-VL-7B-Instruct"
  embedding_model: "openai/clip-vit-large-patch14"

database:
  sqlite_path: "data/prod_drone.db"
  faiss_index_path: "data/prod_index.faiss"
```

---

*This architecture supports the requirements for real-time processing, intelligent alerting, and comprehensive indexing while maintaining scalability and reliability for drone security applications.*