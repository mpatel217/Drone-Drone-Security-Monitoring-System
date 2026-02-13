# Testing Strategy & QA Documentation

## 🎯 Testing Overview

The Drone Security Analyst Agent requires comprehensive testing to ensure reliability, accuracy, and performance. This document outlines our multi-layered testing strategy covering unit tests, integration tests, performance benchmarks, and AI model validation.

## 🧪 Test Architecture

### Testing Pyramid Structure
```
                    ┌─────────────────┐
                    │   E2E Tests     │ (10%)
                    │  Full Pipeline  │
                ┌───┴─────────────────┴───┐
                │   Integration Tests     │ (30%)
                │  Component Interaction │
            ┌───┴─────────────────────────┴───┐
            │        Unit Tests              │ (60%)
            │  Individual Components         │
        └───────────────────────────────────────┘
```

## 📋 Test Cases by Component

### 1. Frame Processing Tests

#### Unit Tests
```python
class TestFrameProcessor:
    
    def test_valid_frame_processing(self, mock_frame_data):
        """Verify successful processing of valid frame data"""
        processor = FrameProcessor()
        result = processor.process_frame(mock_frame_data)
        
        assert result.success == True
        assert result.frame_id == mock_frame_data["frame_id"]
        assert result.processing_time < 2.0  # Performance requirement
    
    def test_invalid_frame_data_handling(self):
        """Test handling of malformed frame data"""
        processor = FrameProcessor()
        invalid_frame = {"invalid": "data"}
        
        with pytest.raises(ValidationError):
            processor.process_frame(invalid_frame)
    
    def test_missing_required_fields(self):
        """Test handling of frames missing required fields"""
        processor = FrameProcessor()
        incomplete_frame = {"frame_id": 1}  # Missing timestamp
        
        result = processor.process_frame(incomplete_frame)
        assert result.success == False
        assert "missing required field" in result.error_message.lower()
    
    @pytest.mark.parametrize("frame_size", [100, 1000, 5000])
    def test_frame_description_length_handling(self, frame_size):
        """Test processing frames with various description lengths"""
        processor = FrameProcessor()
        long_description = "A" * frame_size
        frame = {
            "frame_id": 1,
            "timestamp": "2025-01-01T12:00:00Z",
            "description": long_description
        }
        
        result = processor.process_frame(frame)
        assert result.success == True
```

#### Integration Tests
```python
class TestFrameProcessingIntegration:
    
    def test_yolo_vlm_integration(self, mock_frame_data):
        """Test integration between YOLO detection and VLM analysis"""
        processor = FrameProcessor()
        result = processor.process_frame(mock_frame_data)
        
        # Should have both YOLO detections and VLM analysis
        assert len(result.detections) > 0
        assert result.analysis is not None
        assert len(result.analysis) > 10  # Meaningful analysis text
    
    def test_database_integration(self, temp_database, mock_frame_data):
        """Test that processed frames are correctly stored"""
        processor = FrameProcessor(db_path=temp_database)
        result = processor.process_frame(mock_frame_data)
        
        # Verify database storage
        with sqlite3.connect(temp_database) as conn:
            cursor = conn.execute(
                "SELECT * FROM frames WHERE frame_id = ?", 
                (mock_frame_data["frame_id"],)
            )
            stored_frame = cursor.fetchone()
            assert stored_frame is not None
            assert stored_frame["description"] == mock_frame_data["description"]
```

### 2. Alert System Tests

#### LangChain Agent Tests
```python
class TestSecurityAlertAgent:
    
    @pytest.fixture
    def mock_agent_tools(self):
        """Mock tools for testing agent without external dependencies"""
        return {
            "time_validator": Mock(return_value=True),
            "threat_assessor": Mock(return_value=0.8),
            "alert_logger": Mock(return_value="Alert logged")
        }
    
    def test_vehicle_after_hours_alert(self, mock_agent_tools):
        """Test alert generation for vehicle detected after business hours"""
        agent = SecurityAlertAgent(mock_tools=mock_agent_tools)
        
        frame_data = {
            "frame_id": 1,
            "timestamp": "2025-01-01T23:30:00Z",  # 11:30 PM
            "description": "Blue truck at main gate",
            "detections": [{"class": "truck", "confidence": 0.95}]
        }
        
        result = agent.evaluate_frame(frame_data)
        
        assert result.should_alert == True
        assert result.alert_type == "vehicle_after_hours"
        assert result.severity >= 3
        assert "truck" in result.message.lower()
        assert "23:30" in result.message or "11:30" in result.message
    
    def test_person_in_restricted_zone(self, mock_agent_tools):
        """Test alert for person detected in restricted area"""
        agent = SecurityAlertAgent(mock_tools=mock_agent_tools)
        
        frame_data = {
            "frame_id": 2,
            "timestamp": "2025-01-01T14:30:00Z",
            "description": "Person near secure perimeter",
            "location": {"zone": "restricted"},
            "detections": [{"class": "person", "confidence": 0.87}]
        }
        
        result = agent.evaluate_frame(frame_data)
        
        assert result.should_alert == True
        assert result.alert_type == "intrusion"
        assert "restricted" in result.message.lower()
    
    def test_no_alert_for_normal_activity(self, mock_agent_tools):
        """Test that normal activity doesn't trigger false alerts"""
        agent = SecurityAlertAgent(mock_tools=mock_agent_tools)
        
        frame_data = {
            "frame_id": 3,
            "timestamp": "2025-01-01T10:30:00Z",  # Normal business hours
            "description": "Delivery truck in loading dock",
            "location": {"zone": "loading_dock"},
            "detections": [{"class": "truck", "confidence": 0.92}]
        }
        
        result = agent.evaluate_frame(frame_data)
        
        assert result.should_alert == False
        assert result.reasoning is not None  # Should explain why no alert
    
    @pytest.mark.parametrize("severity,expected_priority", [
        (1, "low"), (2, "low"), (3, "medium"), (4, "high"), (5, "critical")
    ])
    def test_alert_severity_mapping(self, severity, expected_priority, mock_agent_tools):
        """Test correct mapping of severity levels to priority"""
        agent = SecurityAlertAgent(mock_tools=mock_agent_tools)
        
        alert = AlertResult(severity=severity)
        priority = agent.map_severity_to_priority(alert)
        
        assert priority == expected_priority
```

#### Alert Validation Tests
```python
class TestAlertValidation:
    
    def test_alert_rate_limiting(self):
        """Test that duplicate alerts are properly rate-limited"""
        agent = SecurityAlertAgent()
        
        frame_data = {
            "frame_id": 1,
            "timestamp": "2025-01-01T23:30:00Z",
            "description": "Same truck at gate",
            "detections": [{"class": "truck", "confidence": 0.95}]
        }
        
        # First alert should be generated
        result1 = agent.evaluate_frame(frame_data)
        assert result1.should_alert == True
        
        # Immediate duplicate should be suppressed
        frame_data["frame_id"] = 2
        frame_data["timestamp"] = "2025-01-01T23:31:00Z"  # 1 minute later
        
        result2 = agent.evaluate_frame(frame_data)
        assert result2.should_alert == False
        assert "duplicate" in result2.reasoning.lower()
    
    def test_alert_escalation(self):
        """Test alert escalation for repeated violations"""
        agent = SecurityAlertAgent()
        
        base_frame = {
            "timestamp": "2025-01-01T23:30:00Z",
            "description": "Unauthorized vehicle",
            "detections": [{"class": "car", "confidence": 0.9}]
        }
        
        # First violation - normal severity
        frame1 = {**base_frame, "frame_id": 1}
        result1 = agent.evaluate_frame(frame1)
        initial_severity = result1.severity
        
        # Second violation within timeframe - should escalate
        frame2 = {**base_frame, "frame_id": 2, "timestamp": "2025-01-01T23:45:00Z"}
        result2 = agent.evaluate_frame(frame2)
        
        assert result2.severity > initial_severity
        assert "repeated" in result2.message.lower() or "escalated" in result2.message.lower()
```

### 3. Frame Indexing Tests

#### Vector Search Tests
```python
class TestFrameIndexing:
    
    @pytest.fixture
    def populated_index(self, temp_faiss_path):
        """Create index populated with test frames"""
        indexer = FrameIndexer(faiss_path=temp_faiss_path)
        
        test_frames = [
            {"frame_id": 1, "description": "Blue truck at gate", "timestamp": "2025-01-01T10:00:00Z"},
            {"frame_id": 2, "description": "Red car in parking lot", "timestamp": "2025-01-01T11:00:00Z"},
            {"frame_id": 3, "description": "Person walking near building", "timestamp": "2025-01-01T12:00:00Z"},
            {"frame_id": 4, "description": "Delivery van at loading dock", "timestamp": "2025-01-01T13:00:00Z"},
            {"frame_id": 5, "description": "Security guard patrolling", "timestamp": "2025-01-01T14:00:00Z"}
        ]
        
        for frame in test_frames:
            indexer.add_frame(frame)
        
        return indexer
    
    def test_exact_match_search(self, populated_index):
        """Test search with exact description match"""
        results = populated_index.search_frames("blue truck at gate", k=1)
        
        assert len(results) >= 1
        assert results[0]["metadata"]["frame_id"] == 1
        assert "blue truck" in results[0]["content"].lower()
    
    def test_semantic_search(self, populated_index):
        """Test semantic similarity search"""
        results = populated_index.search_frames("vehicle at entrance", k=3)
        
        # Should find truck at gate as most relevant
        assert len(results) >= 1
        frame_ids = [r["metadata"]["frame_id"] for r in results]
        assert 1 in frame_ids  # Blue truck should match "vehicle at entrance"
    
    def test_temporal_filtering(self, populated_index):
        """Test time-based search filtering"""
        results = populated_index.search_frames(
            "any vehicle", 
            k=5, 
            time_filter={"start": "2025-01-01T10:30:00Z", "end": "2025-01-01T13:30:00Z"}
        )
        
        # Should exclude frame 1 (10:00) and include frames 2,4 (11:00, 13:00)
        frame_ids = [r["metadata"]["frame_id"] for r in results]
        assert 1 not in frame_ids
        assert 2 in frame_ids or 4 in frame_ids
    
    def test_empty_query_handling(self, populated_index):
        """Test handling of empty or invalid queries"""
        results = populated_index.search_frames("", k=5)
        assert len(results) == 0
        
        results = populated_index.search_frames(None, k=5)
        assert len(results) == 0
    
    @pytest.mark.performance
    def test_search_performance(self, populated_index):
        """Test search performance meets requirements"""
        import time
        
        start_time = time.time()
        results = populated_index.search_frames("vehicle detection", k=10)
        search_time = time.time() - start_time
        
        assert search_time < 0.1  # Must complete within 100ms
        assert len(results) > 0
```

#### Database Consistency Tests
```python
class TestDatabaseIntegration:
    
    def test_frame_metadata_consistency(self, temp_database):
        """Test consistency between SQLite and FAISS metadata"""
        db_manager = DatabaseManager(temp_database)
        indexer = FrameIndexer(db_manager=db_manager)
        
        frame_data = {
            "frame_id": 1,
            "timestamp": "2025-01-01T12:00:00Z",
            "description": "Test frame for consistency",
            "location": {"zone": "test_zone", "lat": 37.7749, "lon": -122.4194}
        }
        
        # Store in database
        db_frame_id = db_manager.insert_frame(frame_data)
        
        # Add to index
        indexer.add_frame(frame_data)
        
        # Verify consistency
        search_results = indexer.search_frames("test frame", k=1)
        assert len(search_results) == 1
        
        indexed_metadata = search_results[0]["metadata"]
        assert indexed_metadata["frame_id"] == db_frame_id
        assert indexed_metadata["timestamp"] == frame_data["timestamp"]
    
    def test_transaction_rollback(self, temp_database):
        """Test database transaction rollback on errors"""
        db_manager = DatabaseManager(temp_database)
        
        # Simulate transaction that should rollback
        try:
            with db_manager.get_connection() as conn:
                conn.execute("INSERT INTO frames (timestamp, description) VALUES (?, ?)", 
                           ("2025-01-01T12:00:00Z", "Test frame"))
                # Force an error
                conn.execute("INVALID SQL STATEMENT")
        except:
            pass
        
        # Verify rollback occurred
        with db_manager.get_connection() as conn:
            count = conn.execute("SELECT COUNT(*) FROM frames").fetchone()[0]
            assert count == 0  # No frames should be stored due to rollback
```

### 4. Performance Tests

#### Processing Speed Tests
```python
class TestPerformanceRequirements:
    
    def test_frame_processing_speed(self, mock_frame_data):
        """Test that frame processing meets 2-second requirement"""
        processor = FrameProcessor()
        
        start_time = time.time()
        result = processor.process_frame(mock_frame_data)
        processing_time = time.time() - start_time
        
        assert processing_time < 2.0
        assert result.success == True
        
        # Log performance metrics
        logger.info(f"Frame processing took {processing_time:.3f} seconds")
    
    def test_batch_processing_efficiency(self):
        """Test efficiency of batch frame processing"""
        processor = BatchFrameProcessor()
        
        # Create batch of 10 frames
        frames = [
            {
                "frame_id": i,
                "timestamp": f"2025-01-01T{10+i:02d}:00:00Z",
                "description": f"Test frame {i}"
            }
            for i in range(10)
        ]
        
        start_time = time.time()
        results = processor.process_batch(frames)
        batch_time = time.time() - start_time
        
        # Batch should be more efficient than sequential processing
        assert batch_time < len(frames) * 2.0  # Less than 2s per frame
        assert len(results) == len(frames)
        assert all(r.success for r in results)
    
    @pytest.mark.performance
    def test_memory_usage(self, mock_frame_data):
        """Test memory usage stays within bounds"""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        processor = FrameProcessor()
        
        # Process 100 frames
        for i in range(100):
            frame = {**mock_frame_data, "frame_id": i}
            processor.process_frame(frame)
        
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (< 500MB for 100 frames)
        assert memory_increase < 500
        
        logger.info(f"Memory increased by {memory_increase:.1f}MB for 100 frames")
```

### 5. AI Model Validation Tests

#### YOLO Detection Tests
```python
class TestYOLODetection:
    
    def test_object_detection_accuracy(self, sample_images):
        """Test YOLO detection accuracy on known objects"""
        detector = YOLODetector()
        
        # Test with image known to contain a truck
        truck_image = sample_images["truck_at_gate.jpg"]
        detections = detector.detect(truck_image)
        
        # Should detect truck with reasonable confidence
        truck_detections = [d for d in detections if d["class"] == "truck"]
        assert len(truck_detections) >= 1
        assert truck_detections[0]["confidence"] >= 0.5
    
    def test_false_positive_rate(self, sample_images):
        """Test that YOLO doesn't generate excessive false positives"""
        detector = YOLODetector()
        
        # Test with empty scene
        empty_scene = sample_images["empty_parking_lot.jpg"]
        detections = detector.detect(empty_scene)
        
        # Should have minimal or no detections
        high_confidence_detections = [d for d in detections if d["confidence"] > 0.7]
        assert len(high_confidence_detections) <= 1  # Allow for occasional false positive
    
    @pytest.mark.parametrize("confidence_threshold", [0.3, 0.5, 0.7, 0.9])
    def test_confidence_threshold_filtering(self, confidence_threshold):
        """Test detection filtering at various confidence levels"""
        detector = YOLODetector(confidence_threshold=confidence_threshold)
        
        mock_detections = [
            {"class": "car", "confidence": 0.9, "bbox": [0, 0, 100, 100]},
            {"class": "person", "confidence": 0.6, "bbox": [100, 0, 150, 100]},
            {"class": "truck", "confidence": 0.3, "bbox": [200, 0, 300, 100]},
        ]
        
        with patch.object(detector, '_raw_detect', return_value=mock_detections):
            filtered_detections = detector.detect("mock_image")
            
            # Verify filtering
            for detection in filtered_detections:
                assert detection["confidence"] >= confidence_threshold
```

#### VLM Analysis Tests
```python
class TestVLMAnalysis:
    
    def test_scene_description_quality(self, sample_frames):
        """Test quality of VLM-generated scene descriptions"""
        vlm_analyzer = VLMAnalyzer()
        
        frame_data = {
            "frame_id": 1,
            "description": "Blue truck approaching main gate during evening hours"
        }
        
        analysis = vlm_analyzer.analyze_scene(frame_data)
        
        # Analysis should be detailed and relevant
        assert len(analysis) > 50  # Substantial description
        assert "truck" in analysis.lower()
        assert "blue" in analysis.lower() or "vehicle" in analysis.lower()
        
        # Should not contain obvious errors or nonsense
        assert not any(word in analysis.lower() for word in ["undefined", "null", "error"])
    
    def test_context_awareness(self):
        """Test that VLM incorporates contextual information"""
        vlm_analyzer = VLMAnalyzer()
        
        frame_with_context = {
            "frame_id": 1,
            "description": "Vehicle at gate",
            "timestamp": "2025-01-01T23:30:00Z",  # Late night
            "location": {"zone": "security_checkpoint"}
        }
        
        analysis = vlm_analyzer.analyze_scene(frame_with_context)
        
        # Should incorporate time and location context
        assert "night" in analysis.lower() or "evening" in analysis.lower() or "23:" in analysis
        assert "security" in analysis.lower() or "checkpoint" in analysis.lower()
```

## 📊 Test Execution & Reporting

### Test Configuration
```python
# pytest.ini
[tool:pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = 
    --verbose
    --tb=short
    --strict-markers
    --disable-warnings
    --cov=src
    --cov-report=html
    --cov-report=term-missing
    --cov-fail-under=80

markers =
    unit: Unit tests
    integration: Integration tests
    performance: Performance tests
    slow: Tests that take >1 second
    requires_gpu: Tests requiring GPU
    requires_models: Tests requiring AI model downloads
```

### Test Execution Commands
```bash
# Run all tests
pytest

# Run specific test categories
pytest -m unit                    # Unit tests only
pytest -m integration            # Integration tests only
pytest -m "not slow"             # Skip slow tests
pytest -m "not requires_gpu"     # Skip GPU-dependent tests

# Run with coverage
pytest --cov=src --cov-report=html

# Run performance tests
pytest -m performance --benchmark-only

# Run tests for specific component
pytest tests/test_frame_processor.py -v
```

### Continuous Integration Pipeline
```yaml
# .github/workflows/test.yml
name: Test Suite
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: [3.10, 3.11, 3.12]
    
    steps:
    - uses: actions/checkout@v3
    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install pytest pytest-cov pytest-mock
    
    - name: Run unit tests
      run: pytest -m unit --cov=src
    
    - name: Run integration tests
      run: pytest -m integration
    
    - name: Upload coverage reports
      uses: codecov/codecov-action@v3
```

## 🎯 Quality Assurance Checklist

### Pre-Deployment Checklist
- [ ] All unit tests pass (>95% success rate)
- [ ] Integration tests pass (>90% success rate)
- [ ] Code coverage >80% for all components
- [ ] Performance requirements met (<2s frame processing)
- [ ] Memory usage within bounds (<4GB peak)
- [ ] No critical security vulnerabilities
- [ ] All AI models load successfully
- [ ] Database migrations work correctly
- [ ] Error handling covers edge cases
- [ ] Logging captures all important events

### Test Data Requirements
```python
# Test data structure
test_data/
├── frames/
│   ├── vehicle_at_gate.json
│   ├── person_in_restricted_zone.json
│   ├── empty_scene.json
│   └── multiple_objects.json
├── images/
│   ├── sample_truck.jpg
│   ├── sample_person.jpg
│   └── empty_parking_lot.jpg
└── expected_results/
    ├── yolo_detections.json
    ├── vlm_analyses.json
    └── alert_decisions.json
```

## 📈 Test Metrics & KPIs

### Key Performance Indicators
- **Test Coverage**: >80% line coverage, >90% branch coverage
- **Test Execution Time**: Full suite <5 minutes
- **Flaky Test Rate**: <2% (tests that fail intermittently)
- **Alert Accuracy**: >90% appropriate alerts, <5% false positives
- **Processing Speed**: 100% of frames processed within 2-second SLA
- **Search Performance**: 95% of queries complete within 100ms

### Automated Quality Gates
```python
def quality_gate_check():
    """Automated quality checks before deployment"""
    checks = [
        ("test_coverage", lambda: get_coverage() >= 0.8),
        ("performance", lambda: check_processing_speed() < 2.0),
        ("alert_accuracy", lambda: validate_alert_accuracy() >= 0.9),
        ("memory_usage", lambda: check_memory_usage() < 4000),  # 4GB
        ("search_speed", lambda: check_search_performance() < 0.1),
    ]
    
    for check_name, check_func in checks:
        if not check_func():
            raise QualityGateException(f"Quality gate failed: {check_name}")
    
    return True
```

---

*This comprehensive testing strategy ensures the Drone Security Analyst Agent meets all functional, performance, and quality requirements while providing confidence in the system's reliability and accuracy.*