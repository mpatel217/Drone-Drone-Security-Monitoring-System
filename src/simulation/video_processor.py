#!/usr/bin/env python3
"""
Mock video frame processor for Drone Security Agent simulation.

This module simulates video processing capabilities without requiring
actual video files or heavy processing libraries. It generates realistic
frame processing results for testing the AI pipeline components.
"""

import random
import time
import numpy as np
from typing import List, Dict, Tuple, Optional, Any, Iterator
from dataclasses import dataclass, asdict
from pathlib import Path
from datetime import datetime, timedelta
from enum import Enum
import json

from ..config.constants import VISDRONE_CLASSES, SECURITY_ZONES
from ..utils.helpers import get_timestamp
from ..utils.exceptions import ProcessingError, ValidationError
from ..utils.logging_config import get_logger
from .frame_simulator import FrameSimulator, SecurityScenario, FrameData
from .visdrone_data import VisdroneDataGenerator, VisdroneImage


class ProcessingStatus(Enum):
    """Video processing status."""
    IDLE = "idle"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"


class DetectionQuality(Enum):
    """Quality of object detection."""
    EXCELLENT = "excellent"  # >95% confidence
    GOOD = "good"           # 80-95% confidence  
    FAIR = "fair"           # 60-80% confidence
    POOR = "poor"           # <60% confidence


@dataclass
class ProcessingMetrics:
    """Performance metrics for video processing."""
    frames_processed: int
    processing_time: float  # seconds
    average_fps: float
    detection_count: int
    error_count: int
    memory_usage_mb: float
    cpu_usage_percent: float
    gpu_usage_percent: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class ProcessingResult:
    """Result of video frame processing."""
    frame_id: int
    timestamp: str
    processing_time_ms: float
    detections: List[Dict[str, Any]]
    quality_score: float
    confidence_scores: List[float] 
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class MockVideoProcessor:
    """
    Mock video processor that simulates realistic video processing behavior.
    
    This class generates realistic processing results without actual video processing,
    including timing delays, quality variations, and occasional errors.
    """
    
    def __init__(
        self,
        target_fps: float = 30.0,
        processing_delay: float = 0.1,  # seconds per frame
        error_rate: float = 0.02,  # 2% error rate
        quality_variation: bool = True,
        gpu_simulation: bool = True
    ):
        """
        Initialize the mock video processor.
        
        Args:
            target_fps: Target processing frame rate
            processing_delay: Simulated processing delay per frame
            error_rate: Probability of processing errors
            quality_variation: Whether to simulate quality variations
            gpu_simulation: Whether to simulate GPU usage
        """
        self.target_fps = target_fps
        self.processing_delay = processing_delay
        self.error_rate = error_rate
        self.quality_variation = quality_variation
        self.gpu_simulation = gpu_simulation
        
        self.status = ProcessingStatus.IDLE
        self.logger = get_logger("video_processor")
        
        # Initialize simulators
        self.frame_simulator = FrameSimulator()
        self.visdrone_generator = VisdroneDataGenerator()
        
        # Processing state
        self.frames_processed = 0
        self.total_processing_time = 0.0
        self.error_count = 0
        self.current_batch_id = None
        
        # Performance simulation
        self.base_cpu_usage = random.uniform(15, 25)
        self.base_memory_usage = random.uniform(500, 800)  # MB
        self.base_gpu_usage = random.uniform(40, 60) if gpu_simulation else 0
        
        self.logger.info("Mock video processor initialized", extra={
            "target_fps": target_fps,
            "processing_delay": processing_delay,
            "error_rate": error_rate
        })
    
    def process_frame(
        self, 
        frame_data: Optional[FrameData] = None,
        scenario: Optional[SecurityScenario] = None
    ) -> ProcessingResult:
        """
        Process a single frame and return detection results.
        
        Args:
            frame_data: Frame data to process (if None, generates random)
            scenario: Security scenario context
            
        Returns:
            Processing result with detections
        """
        start_time = time.time()
        frame_id = self.frames_processed + 1
        
        try:
            # Simulate processing delay
            time.sleep(self.processing_delay * random.uniform(0.8, 1.2))
            
            # Generate or use provided frame data
            if frame_data is None:
                frame_data = self.frame_simulator.generate_frame(frame_id, scenario)
            
            # Simulate processing errors
            if random.random() < self.error_rate:
                self.error_count += 1
                error_msg = self._generate_processing_error()
                self.logger.warning(f"Processing error for frame {frame_id}: {error_msg}")
                
                return ProcessingResult(
                    frame_id=frame_id,
                    timestamp=get_timestamp(),
                    processing_time_ms=(time.time() - start_time) * 1000,
                    detections=[],
                    quality_score=0.0,
                    confidence_scores=[],
                    error_message=error_msg
                )
            
            # Generate realistic detections based on frame data
            detections = self._generate_detections(frame_data)
            
            # Calculate quality metrics
            confidence_scores = [det['confidence'] for det in detections]
            quality_score = self._calculate_quality_score(confidence_scores, detections)
            
            # Apply quality variations
            if self.quality_variation:
                detections, confidence_scores = self._apply_quality_variations(
                    detections, confidence_scores
                )
            
            processing_time = (time.time() - start_time) * 1000
            self.frames_processed += 1
            self.total_processing_time += processing_time / 1000
            
            result = ProcessingResult(
                frame_id=frame_id,
                timestamp=get_timestamp(),
                processing_time_ms=processing_time,
                detections=detections,
                quality_score=quality_score,
                confidence_scores=confidence_scores
            )
            
            self.logger.debug(f"Processed frame {frame_id}: {len(detections)} detections", extra={
                "processing_time_ms": processing_time,
                "quality_score": quality_score,
                "detection_count": len(detections)
            })
            
            return result
            
        except Exception as e:
            self.error_count += 1
            error_msg = f"Unexpected processing error: {str(e)}"
            self.logger.error(error_msg)
            
            return ProcessingResult(
                frame_id=frame_id,
                timestamp=get_timestamp(),
                processing_time_ms=(time.time() - start_time) * 1000,
                detections=[],
                quality_score=0.0,
                confidence_scores=[],
                error_message=error_msg
            )
    
    def process_batch(
        self,
        num_frames: int,
        scenario_sequence: List[SecurityScenario] = None,
        batch_id: str = None
    ) -> Iterator[ProcessingResult]:
        """
        Process a batch of frames as a generator.
        
        Args:
            num_frames: Number of frames to process
            scenario_sequence: Sequence of scenarios (cycles if shorter than num_frames)
            batch_id: Identifier for this batch
            
        Yields:
            Processing results for each frame
        """
        self.status = ProcessingStatus.PROCESSING
        self.current_batch_id = batch_id or f"batch_{get_timestamp()}"
        
        self.logger.info(f"Starting batch processing: {num_frames} frames", extra={
            "batch_id": self.current_batch_id,
            "num_frames": num_frames
        })
        
        try:
            for i in range(num_frames):
                if self.status != ProcessingStatus.PROCESSING:
                    break
                
                # Select scenario if sequence provided
                scenario = None
                if scenario_sequence:
                    scenario = scenario_sequence[i % len(scenario_sequence)]
                
                # Process frame
                result = self.process_frame(scenario=scenario)
                yield result
                
                # Simulate realistic frame rate
                if self.target_fps > 0:
                    expected_interval = 1.0 / self.target_fps
                    time.sleep(max(0, expected_interval - self.processing_delay))
        
        except Exception as e:
            self.logger.error(f"Batch processing failed: {e}")
            self.status = ProcessingStatus.FAILED
            raise ProcessingError(f"Batch processing failed: {e}")
        
        finally:
            if self.status == ProcessingStatus.PROCESSING:
                self.status = ProcessingStatus.COMPLETED
            self.current_batch_id = None
            
            self.logger.info("Batch processing completed", extra={
                "frames_processed": self.frames_processed,
                "total_errors": self.error_count
            })
    
    def get_processing_metrics(self) -> ProcessingMetrics:
        """Get current processing performance metrics."""
        avg_fps = 0.0
        if self.total_processing_time > 0:
            avg_fps = self.frames_processed / self.total_processing_time
        
        # Simulate system resource usage
        cpu_usage = self.base_cpu_usage + random.uniform(-5, 15)
        memory_usage = self.base_memory_usage + (self.frames_processed * 0.1)
        gpu_usage = self.base_gpu_usage + random.uniform(-10, 20) if self.gpu_simulation else 0
        
        # Keep within realistic bounds
        cpu_usage = max(0, min(100, cpu_usage))
        gpu_usage = max(0, min(100, gpu_usage))
        
        return ProcessingMetrics(
            frames_processed=self.frames_processed,
            processing_time=self.total_processing_time,
            average_fps=avg_fps,
            detection_count=0,  # Would be calculated from results
            error_count=self.error_count,
            memory_usage_mb=memory_usage,
            cpu_usage_percent=cpu_usage,
            gpu_usage_percent=gpu_usage
        )
    
    def reset_metrics(self) -> None:
        """Reset processing metrics and counters."""
        self.frames_processed = 0
        self.total_processing_time = 0.0
        self.error_count = 0
        self.status = ProcessingStatus.IDLE
        self.logger.info("Processing metrics reset")
    
    def pause_processing(self) -> None:
        """Pause current processing."""
        if self.status == ProcessingStatus.PROCESSING:
            self.status = ProcessingStatus.PAUSED
            self.logger.info("Processing paused")
    
    def resume_processing(self) -> None:
        """Resume paused processing."""
        if self.status == ProcessingStatus.PAUSED:
            self.status = ProcessingStatus.PROCESSING
            self.logger.info("Processing resumed")
    
    def stop_processing(self) -> None:
        """Stop current processing."""
        self.status = ProcessingStatus.IDLE
        self.logger.info("Processing stopped")
    
    def _generate_detections(self, frame_data: FrameData) -> List[Dict[str, Any]]:
        """Generate realistic object detections from frame data."""
        detections = []
        
        for detection in frame_data.detections:
            # Convert to standard detection format
            det = {
                "class_id": detection.class_id,
                "class_name": VISDRONE_CLASSES.get(detection.class_id, "unknown"),
                "confidence": detection.confidence,
                "bbox": detection.bbox,
                "tracking_id": detection.tracking_id,
                "attributes": detection.attributes or {}
            }
            
            # Add processing-specific metadata
            det.update({
                "detection_time": get_timestamp(),
                "processing_method": "yolo_simulation",
                "quality": self._assess_detection_quality(detection.confidence),
                "is_alert_worthy": detection.confidence > 0.8 and detection.class_id in [1, 2, 6]
            })
            
            detections.append(det)
        
        # Simulate occasional false positives/negatives
        if random.random() < 0.05:  # 5% chance
            self._add_false_detection(detections)
        
        if random.random() < 0.03 and detections:  # 3% chance
            detections.pop(random.randint(0, len(detections) - 1))  # Remove detection
        
        return detections
    
    def _calculate_quality_score(
        self, 
        confidence_scores: List[float], 
        detections: List[Dict[str, Any]]
    ) -> float:
        """Calculate overall frame quality score."""
        if not confidence_scores:
            return 0.0
        
        # Base score from average confidence
        avg_confidence = sum(confidence_scores) / len(confidence_scores)
        
        # Penalize for too many or too few detections
        detection_penalty = 0.0
        num_detections = len(detections)
        
        if num_detections == 0:
            detection_penalty = 0.3
        elif num_detections > 50:  # Too crowded
            detection_penalty = 0.2
        elif num_detections < 2:   # Too sparse
            detection_penalty = 0.1
        
        # Bonus for high-confidence detections
        high_conf_bonus = sum(1 for score in confidence_scores if score > 0.9) * 0.02
        
        quality = avg_confidence - detection_penalty + high_conf_bonus
        return max(0.0, min(1.0, quality))
    
    def _apply_quality_variations(
        self, 
        detections: List[Dict[str, Any]], 
        confidence_scores: List[float]
    ) -> Tuple[List[Dict[str, Any]], List[float]]:
        """Apply realistic quality variations to detections."""
        # Simulate lighting/weather effects
        weather_factor = random.uniform(0.9, 1.1)
        lighting_factor = random.uniform(0.85, 1.15)
        
        modified_detections = []
        modified_scores = []
        
        for detection, score in zip(detections, confidence_scores):
            # Apply environmental factors
            modified_score = score * weather_factor * lighting_factor
            modified_score = max(0.1, min(0.99, modified_score))  # Keep in bounds
            
            # Update detection
            modified_detection = detection.copy()
            modified_detection['confidence'] = modified_score
            modified_detection['quality'] = self._assess_detection_quality(modified_score)
            
            # Occasionally adjust bounding box slightly (simulation of detection variance)
            if random.random() < 0.1:
                bbox = modified_detection['bbox'].copy()
                noise = random.uniform(-2, 2)
                bbox[0] += noise  # x adjustment
                bbox[1] += noise  # y adjustment
                modified_detection['bbox'] = bbox
            
            modified_detections.append(modified_detection)
            modified_scores.append(modified_score)
        
        return modified_detections, modified_scores
    
    def _assess_detection_quality(self, confidence: float) -> str:
        """Assess detection quality based on confidence score."""
        if confidence >= 0.95:
            return DetectionQuality.EXCELLENT.value
        elif confidence >= 0.80:
            return DetectionQuality.GOOD.value
        elif confidence >= 0.60:
            return DetectionQuality.FAIR.value
        else:
            return DetectionQuality.POOR.value
    
    def _add_false_detection(self, detections: List[Dict[str, Any]]) -> None:
        """Add a false positive detection."""
        false_detection = {
            "class_id": random.choice([1, 2, 3, 4]),  # Common false positive classes
            "class_name": VISDRONE_CLASSES.get(random.choice([1, 2, 3, 4]), "unknown"),
            "confidence": random.uniform(0.3, 0.6),  # Low confidence
            "bbox": [
                random.randint(0, 1700),
                random.randint(0, 900), 
                random.randint(20, 100),
                random.randint(20, 100)
            ],
            "tracking_id": None,
            "attributes": {"false_positive": True},
            "detection_time": get_timestamp(),
            "processing_method": "yolo_simulation",
            "quality": DetectionQuality.POOR.value,
            "is_alert_worthy": False
        }
        detections.append(false_detection)
    
    def _generate_processing_error(self) -> str:
        """Generate realistic processing error messages."""
        errors = [
            "GPU memory allocation failed",
            "Model inference timeout", 
            "Invalid frame format detected",
            "Network connection interrupted",
            "Insufficient system resources",
            "Model loading failed",
            "Frame decoding error",
            "CUDA runtime error"
        ]
        return random.choice(errors)


class VideoStreamSimulator:
    """Simulates a continuous video stream for testing."""
    
    def __init__(
        self,
        stream_name: str = "drone_camera_1",
        fps: float = 30.0,
        scenario_duration: int = 300  # seconds
    ):
        """
        Initialize video stream simulator.
        
        Args:
            stream_name: Name/identifier for the stream
            fps: Frames per second
            scenario_duration: How long each scenario runs
        """
        self.stream_name = stream_name
        self.fps = fps
        self.scenario_duration = scenario_duration
        
        self.processor = MockVideoProcessor(target_fps=fps)
        self.logger = get_logger(f"stream_{stream_name}")
        
        self.is_streaming = False
        self.current_scenario = None
        self.scenario_start_time = None
        
    def start_stream(self, initial_scenario: SecurityScenario = None) -> None:
        """Start the simulated video stream."""
        self.is_streaming = True
        self.current_scenario = initial_scenario or SecurityScenario.NORMAL_ACTIVITY
        self.scenario_start_time = time.time()
        
        self.logger.info(f"Started video stream: {self.stream_name}", extra={
            "fps": self.fps,
            "initial_scenario": self.current_scenario.value
        })
    
    def stop_stream(self) -> None:
        """Stop the simulated video stream."""
        self.is_streaming = False
        self.processor.stop_processing()
        self.logger.info(f"Stopped video stream: {self.stream_name}")
    
    def get_next_frame(self) -> Optional[ProcessingResult]:
        """Get the next processed frame from the stream."""
        if not self.is_streaming:
            return None
            
        # Check if we should change scenario
        if (time.time() - self.scenario_start_time) > self.scenario_duration:
            self._switch_scenario()
        
        # Process and return frame
        return self.processor.process_frame(scenario=self.current_scenario)
    
    def _switch_scenario(self) -> None:
        """Switch to a new random scenario."""
        scenarios = list(SecurityScenario)
        # Avoid repeating the same scenario
        available = [s for s in scenarios if s != self.current_scenario]
        self.current_scenario = random.choice(available)
        self.scenario_start_time = time.time()
        
        self.logger.info(f"Switched to scenario: {self.current_scenario.value}")


if __name__ == "__main__":
    # Test the mock video processor
    print("🎬 Testing Mock Video Processor...")
    
    processor = MockVideoProcessor(
        target_fps=10.0,  # Slower for testing
        processing_delay=0.05,
        error_rate=0.1  # Higher error rate for testing
    )
    
    # Test single frame processing
    print("Testing single frame processing...")
    result = processor.process_frame()
    print(f"Frame {result.frame_id}: {len(result.detections)} detections, "
          f"quality={result.quality_score:.2f}")
    
    # Test batch processing
    print("\nTesting batch processing...")
    scenarios = [SecurityScenario.NORMAL_ACTIVITY, SecurityScenario.SUSPICIOUS_PERSON]
    
    results = []
    for result in processor.process_batch(5, scenarios):
        results.append(result)
        print(f"Frame {result.frame_id}: {len(result.detections)} detections")
    
    # Print metrics
    metrics = processor.get_processing_metrics()
    print(f"\n📊 Processing Metrics:")
    print(f"   Frames processed: {metrics.frames_processed}")
    print(f"   Average FPS: {metrics.average_fps:.1f}")
    print(f"   Error count: {metrics.error_count}")
    print(f"   CPU usage: {metrics.cpu_usage_percent:.1f}%")
    print(f"   Memory usage: {metrics.memory_usage_mb:.1f} MB")
    
    # Test stream simulator
    print("\nTesting video stream simulator...")
    stream = VideoStreamSimulator("test_stream", fps=5.0, scenario_duration=10)
    stream.start_stream(SecurityScenario.NORMAL_ACTIVITY)
    
    for i in range(3):
        frame_result = stream.get_next_frame()
        if frame_result:
            print(f"Stream frame {frame_result.frame_id}: {len(frame_result.detections)} detections")
        time.sleep(0.5)
    
    stream.stop_stream()
    print("✅ Mock video processor testing completed!")