#!/usr/bin/env python3
"""
Unified Detection Pipeline for Drone Security Agent.

This module coordinates YOLOv10, VLM, and CLIP models to provide
comprehensive analysis of drone surveillance footage with intelligent
threat detection, semantic understanding, and indexing capabilities.
"""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Tuple, Optional, Any, Union, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum
import numpy as np
from PIL import Image

from ..config.constants import ALERT_TYPES, SECURITY_ZONES
from ..config.settings import get_settings
from ..utils.exceptions import ModelError, ProcessingError, ValidationError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp, format_duration
from .yolo_detector import YOLOv10Detector, DetectionConfig, DetectionResult
from .vlm_analyzer import VLMAnalyzer, AnalysisConfig, VLMAnalysisResult, AnalysisType
from .clip_embedder import CLIPEmbedder, EmbeddingConfig, EmbeddingResult, SearchResult


class PipelineMode(Enum):
    """Pipeline execution modes."""
    SEQUENTIAL = "sequential"    # Process models one after another
    PARALLEL = "parallel"       # Process models simultaneously
    ADAPTIVE = "adaptive"       # Adapt based on content and load
    STREAMING = "streaming"     # Real-time streaming mode


class ProcessingPriority(Enum):
    """Processing priority levels."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class PipelineConfig:
    """Configuration for detection pipeline."""
    # Model configurations
    yolo_config: DetectionConfig
    vlm_config: AnalysisConfig
    clip_config: EmbeddingConfig
    
    # Pipeline settings
    mode: PipelineMode = PipelineMode.PARALLEL
    enable_yolo: bool = True
    enable_vlm: bool = True
    enable_clip: bool = True
    
    # Performance settings
    max_workers: int = 4
    timeout_seconds: float = 30.0
    batch_size: int = 1
    
    # Quality settings
    min_detection_confidence: float = 0.5
    enable_smart_cropping: bool = True
    enable_result_fusion: bool = True
    
    # Indexing settings
    auto_index_embeddings: bool = True
    similarity_threshold: float = 0.7
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['mode'] = self.mode.value
        data['yolo_config'] = self.yolo_config.to_dict()
        data['vlm_config'] = self.vlm_config.to_dict()
        data['clip_config'] = self.clip_config.to_dict()
        return data


@dataclass
class PipelineResult:
    """Complete pipeline processing result."""
    image_id: str
    # Component results
    detection_result: Optional[DetectionResult]
    vlm_result: Optional[VLMAnalysisResult]
    embedding_result: Optional[EmbeddingResult]
    similar_results: List[SearchResult]
    
    # Fusion results
    combined_confidence: float
    security_alert_level: str
    key_findings: List[str]
    recommendations: List[str]
    
    # Performance metrics
    total_processing_time_ms: float
    component_times: Dict[str, float]
    
    # Metadata
    timestamp: str
    pipeline_config: Dict[str, Any]
    error_messages: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        if self.detection_result:
            data['detection_result'] = self.detection_result.to_dict()
        if self.vlm_result:
            data['vlm_result'] = self.vlm_result.to_dict()
        if self.embedding_result:
            data['embedding_result'] = self.embedding_result.to_dict()
        data['similar_results'] = [r.to_dict() for r in self.similar_results]
        return data
    
    def has_security_alert(self) -> bool:
        """Check if result indicates a security alert."""
        return self.security_alert_level in ["high", "critical"]
    
    def get_alert_summary(self) -> Dict[str, Any]:
        """Get alert summary for notifications."""
        return {
            "image_id": self.image_id,
            "alert_level": self.security_alert_level,
            "confidence": self.combined_confidence,
            "key_findings": self.key_findings,
            "timestamp": self.timestamp,
            "requires_attention": self.has_security_alert()
        }


class DetectionPipeline:
    """
    Unified detection pipeline coordinating all AI models.
    
    This class orchestrates YOLOv10, VLM, and CLIP models to provide
    comprehensive analysis with intelligent coordination, result fusion,
    and performance optimization.
    """
    
    def __init__(self, config: PipelineConfig):
        """
        Initialize detection pipeline.
        
        Args:
            config: Pipeline configuration
        """
        self.config = config
        self.settings = get_settings()
        self.logger = get_logger("detection_pipeline")
        
        # Initialize AI components
        self.yolo_detector = None
        self.vlm_analyzer = None
        self.clip_embedder = None
        
        # Pipeline state
        self.is_initialized = False
        self.processing_stats = {
            "total_processed": 0,
            "successful_processed": 0,
            "failed_processed": 0,
            "total_processing_time": 0.0
        }
        
        # Thread pool for parallel processing
        self.executor = ThreadPoolExecutor(max_workers=self.config.max_workers)
        
        # Callbacks for results
        self.result_callbacks: List[Callable[[PipelineResult], None]] = []
        self.alert_callbacks: List[Callable[[Dict[str, Any]], None]] = []
        
        self.logger.info("Detection pipeline initialized", extra={
            "mode": self.config.mode.value,
            "enabled_models": self._get_enabled_models()
        })
    
    def initialize_models(self) -> bool:
        """
        Initialize all AI models.
        
        Returns:
            True if initialization successful
        """
        try:
            self.logger.info("Initializing AI models...")
            
            # Initialize YOLOv10 detector
            if self.config.enable_yolo:
                self.logger.info("Loading YOLOv10 detector...")
                self.yolo_detector = YOLOv10Detector(self.config.yolo_config)
                self.yolo_detector.load_model()
                self.logger.info("✅ YOLOv10 detector loaded")
            
            # Initialize VLM analyzer
            if self.config.enable_vlm:
                self.logger.info("Loading VLM analyzer...")
                self.vlm_analyzer = VLMAnalyzer(self.config.vlm_config)
                self.vlm_analyzer.load_model()
                self.logger.info("✅ VLM analyzer loaded")
            
            # Initialize CLIP embedder
            if self.config.enable_clip:
                self.logger.info("Loading CLIP embedder...")
                self.clip_embedder = CLIPEmbedder(self.config.clip_config)
                self.clip_embedder.load_model()
                self.logger.info("✅ CLIP embedder loaded")
            
            self.is_initialized = True
            self.logger.info("🎉 All AI models initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Model initialization failed: {e}")
            self.is_initialized = False
            return False
    
    def process_image(
        self,
        image: Union[np.ndarray, Image.Image, str, Path],
        image_id: str,
        priority: ProcessingPriority = ProcessingPriority.NORMAL,
        custom_analysis_prompt: Optional[str] = None
    ) -> PipelineResult:
        """
        Process a single image through the complete pipeline.
        
        Args:
            image: Image to process
            image_id: Unique identifier for the image
            priority: Processing priority
            custom_analysis_prompt: Optional custom VLM prompt
            
        Returns:
            Complete pipeline result
        """
        if not self.is_initialized:
            raise ModelError("Pipeline not initialized. Call initialize_models() first.")
        
        start_time = time.time()
        
        self.logger.info(f"Processing image: {image_id}", extra={
            "priority": priority.value,
            "mode": self.config.mode.value
        })
        
        # Initialize result containers
        detection_result = None
        vlm_result = None
        embedding_result = None
        similar_results = []
        component_times = {}
        error_messages = []
        
        try:
            if self.config.mode == PipelineMode.SEQUENTIAL:
                # Sequential processing
                detection_result, vlm_result, embedding_result, similar_results, component_times = \
                    self._process_sequential(image, image_id, custom_analysis_prompt)
            
            elif self.config.mode == PipelineMode.PARALLEL:
                # Parallel processing
                detection_result, vlm_result, embedding_result, similar_results, component_times = \
                    self._process_parallel(image, image_id, custom_analysis_prompt)
            
            elif self.config.mode == PipelineMode.ADAPTIVE:
                # Adaptive processing based on content
                detection_result, vlm_result, embedding_result, similar_results, component_times = \
                    self._process_adaptive(image, image_id, custom_analysis_prompt)
            
            else:  # STREAMING
                # Streaming mode with optimizations
                detection_result, vlm_result, embedding_result, similar_results, component_times = \
                    self._process_streaming(image, image_id, custom_analysis_prompt)
            
        except Exception as e:
            error_msg = f"Pipeline processing failed: {e}"
            self.logger.error(error_msg)
            error_messages.append(error_msg)
        
        # Fuse results and generate insights
        try:
            combined_confidence, alert_level, key_findings, recommendations = \
                self._fuse_results(detection_result, vlm_result, embedding_result)
        except Exception as e:
            self.logger.warning(f"Result fusion failed: {e}")
            combined_confidence = 0.0
            alert_level = "unknown"
            key_findings = []
            recommendations = []
            error_messages.append(f"Fusion error: {e}")
        
        # Create final result
        total_time = (time.time() - start_time) * 1000
        
        result = PipelineResult(
            image_id=image_id,
            detection_result=detection_result,
            vlm_result=vlm_result,
            embedding_result=embedding_result,
            similar_results=similar_results,
            combined_confidence=combined_confidence,
            security_alert_level=alert_level,
            key_findings=key_findings,
            recommendations=recommendations,
            total_processing_time_ms=total_time,
            component_times=component_times,
            timestamp=get_timestamp(),
            pipeline_config={"mode": self.config.mode.value},
            error_messages=error_messages
        )
        
        # Update statistics
        self.processing_stats["total_processed"] += 1
        if not error_messages:
            self.processing_stats["successful_processed"] += 1
        else:
            self.processing_stats["failed_processed"] += 1
        self.processing_stats["total_processing_time"] += total_time
        
        # Auto-index if enabled
        if self.config.auto_index_embeddings and embedding_result:
            try:
                self.clip_embedder.add_to_index(embedding_result)
            except Exception as e:
                self.logger.warning(f"Auto-indexing failed: {e}")
        
        # Notify callbacks
        self._notify_callbacks(result)
        
        self.logger.info(f"Pipeline processing completed: {image_id}", extra={
            "total_time_ms": total_time,
            "alert_level": alert_level,
            "has_errors": bool(error_messages)
        })
        
        return result
    
    def process_batch(
        self,
        images: List[Union[np.ndarray, Image.Image, str, Path]],
        image_ids: List[str],
        priority: ProcessingPriority = ProcessingPriority.NORMAL
    ) -> List[PipelineResult]:
        """
        Process a batch of images.
        
        Args:
            images: List of images to process
            image_ids: List of image identifiers
            priority: Processing priority
            
        Returns:
            List of pipeline results
        """
        if len(images) != len(image_ids):
            raise ValidationError("Number of images must match number of image IDs")
        
        self.logger.info(f"Processing batch: {len(images)} images")
        
        # Process based on batch size
        results = []
        batch_size = self.config.batch_size
        
        for i in range(0, len(images), batch_size):
            batch_images = images[i:i + batch_size]
            batch_ids = image_ids[i:i + batch_size]
            
            # Process batch in parallel
            if self.config.mode in [PipelineMode.PARALLEL, PipelineMode.ADAPTIVE]:
                batch_results = self._process_batch_parallel(batch_images, batch_ids, priority)
            else:
                batch_results = self._process_batch_sequential(batch_images, batch_ids, priority)
            
            results.extend(batch_results)
        
        return results
    
    def add_result_callback(self, callback: Callable[[PipelineResult], None]) -> None:
        """Add callback for processing results."""
        self.result_callbacks.append(callback)
    
    def add_alert_callback(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Add callback for security alerts."""
        self.alert_callbacks.append(callback)
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get pipeline performance metrics."""
        metrics = {
            "processing_stats": self.processing_stats.copy(),
            "average_processing_time_ms": 0.0,
            "success_rate": 0.0,
            "component_metrics": {}
        }
        
        # Calculate averages
        if self.processing_stats["total_processed"] > 0:
            metrics["average_processing_time_ms"] = (
                self.processing_stats["total_processing_time"] / 
                self.processing_stats["total_processed"]
            )
            metrics["success_rate"] = (
                self.processing_stats["successful_processed"] / 
                self.processing_stats["total_processed"]
            )
        
        # Get component metrics
        if self.yolo_detector:
            metrics["component_metrics"]["yolo"] = self.yolo_detector.get_performance_metrics()
        if self.vlm_analyzer:
            metrics["component_metrics"]["vlm"] = self.vlm_analyzer.get_performance_metrics()
        if self.clip_embedder:
            metrics["component_metrics"]["clip"] = self.clip_embedder.get_performance_metrics()
        
        return metrics
    
    def cleanup(self) -> None:
        """Cleanup resources."""
        if self.executor:
            self.executor.shutdown(wait=True)
        
        # Save indexes if enabled
        if self.clip_embedder and self.config.auto_index_embeddings:
            self.clip_embedder.save_index()
        
        self.logger.info("Pipeline cleanup completed")
    
    def _process_sequential(
        self, 
        image: Union[np.ndarray, Image.Image, str, Path],
        image_id: str,
        custom_prompt: Optional[str]
    ) -> Tuple[Optional[DetectionResult], Optional[VLMAnalysisResult], Optional[EmbeddingResult], List[SearchResult], Dict[str, float]]:
        """Process image sequentially through all models."""
        detection_result = None
        vlm_result = None
        embedding_result = None
        similar_results = []
        component_times = {}
        
        # Step 1: YOLO Detection
        if self.config.enable_yolo and self.yolo_detector:
            start_time = time.time()
            try:
                detection_result = self.yolo_detector.detect(image, image_id)
                component_times["yolo"] = (time.time() - start_time) * 1000
            except Exception as e:
                self.logger.warning(f"YOLO detection failed: {e}")
                component_times["yolo"] = (time.time() - start_time) * 1000
        
        # Step 2: VLM Analysis (using YOLO results as context)
        if self.config.enable_vlm and self.vlm_analyzer:
            start_time = time.time()
            try:
                detections = detection_result.detections if detection_result else None
                vlm_result = self.vlm_analyzer.analyze_frame(
                    image, AnalysisType.SECURITY, detections, image_id, custom_prompt
                )
                component_times["vlm"] = (time.time() - start_time) * 1000
            except Exception as e:
                self.logger.warning(f"VLM analysis failed: {e}")
                component_times["vlm"] = (time.time() - start_time) * 1000
        
        # Step 3: CLIP Embedding and Search
        if self.config.enable_clip and self.clip_embedder:
            start_time = time.time()
            try:
                embedding_result = self.clip_embedder.embed_image(image, image_id)
                
                # Find similar images
                similar_results = self.clip_embedder.search(
                    embedding_result.embedding, 
                    top_k=5,
                    similarity_threshold=self.config.similarity_threshold
                )
                component_times["clip"] = (time.time() - start_time) * 1000
            except Exception as e:
                self.logger.warning(f"CLIP processing failed: {e}")
                component_times["clip"] = (time.time() - start_time) * 1000
        
        return detection_result, vlm_result, embedding_result, similar_results, component_times
    
    def _process_parallel(
        self,
        image: Union[np.ndarray, Image.Image, str, Path],
        image_id: str,
        custom_prompt: Optional[str]
    ) -> Tuple[Optional[DetectionResult], Optional[VLMAnalysisResult], Optional[EmbeddingResult], List[SearchResult], Dict[str, float]]:
        """Process image in parallel through all models."""
        futures = {}
        component_times = {}
        
        # Submit tasks
        if self.config.enable_yolo and self.yolo_detector:
            futures["yolo"] = self.executor.submit(
                self._safe_yolo_detect, image, image_id
            )
        
        if self.config.enable_vlm and self.vlm_analyzer:
            futures["vlm"] = self.executor.submit(
                self._safe_vlm_analyze, image, image_id, custom_prompt
            )
        
        if self.config.enable_clip and self.clip_embedder:
            futures["clip"] = self.executor.submit(
                self._safe_clip_process, image, image_id
            )
        
        # Collect results
        detection_result = None
        vlm_result = None
        embedding_result = None
        similar_results = []
        
        for component, future in futures.items():
            try:
                start_time = time.time()
                result = future.result(timeout=self.config.timeout_seconds)
                component_times[component] = (time.time() - start_time) * 1000
                
                if component == "yolo":
                    detection_result = result
                elif component == "vlm":
                    vlm_result = result
                elif component == "clip":
                    embedding_result, similar_results = result
                    
            except Exception as e:
                self.logger.warning(f"{component} processing failed: {e}")
                component_times[component] = 0.0
        
        return detection_result, vlm_result, embedding_result, similar_results, component_times
    
    def _process_adaptive(
        self,
        image: Union[np.ndarray, Image.Image, str, Path],
        image_id: str,
        custom_prompt: Optional[str]
    ) -> Tuple[Optional[DetectionResult], Optional[VLMAnalysisResult], Optional[EmbeddingResult], List[SearchResult], Dict[str, float]]:
        """Process image adaptively based on content and load."""
        # For now, use parallel processing
        # In a full implementation, this would adapt based on system load,
        # image complexity, and previous results
        return self._process_parallel(image, image_id, custom_prompt)
    
    def _process_streaming(
        self,
        image: Union[np.ndarray, Image.Image, str, Path],
        image_id: str,
        custom_prompt: Optional[str]
    ) -> Tuple[Optional[DetectionResult], Optional[VLMAnalysisResult], Optional[EmbeddingResult], List[SearchResult], Dict[str, float]]:
        """Process image in streaming mode with optimizations."""
        # For streaming, prioritize speed over thoroughness
        # Skip VLM if YOLO confidence is very low (likely no interesting objects)
        
        detection_result = None
        vlm_result = None
        embedding_result = None
        similar_results = []
        component_times = {}
        
        # Always run YOLO first for initial assessment
        if self.config.enable_yolo and self.yolo_detector:
            start_time = time.time()
            try:
                detection_result = self.yolo_detector.detect(image, image_id)
                component_times["yolo"] = (time.time() - start_time) * 1000
            except Exception as e:
                self.logger.warning(f"YOLO detection failed: {e}")
                component_times["yolo"] = (time.time() - start_time) * 1000
        
        # Decide on further processing based on detections
        process_further = True
        if detection_result:
            max_confidence = max([det.confidence for det in detection_result.detections], default=0.0)
            if max_confidence < self.config.min_detection_confidence:
                process_further = False
                self.logger.debug(f"Skipping detailed analysis for {image_id}: low confidence")
        
        if process_further:
            # Process VLM and CLIP in parallel
            futures = {}
            
            if self.config.enable_vlm and self.vlm_analyzer:
                futures["vlm"] = self.executor.submit(
                    self._safe_vlm_analyze, image, image_id, custom_prompt,
                    detection_result.detections if detection_result else None
                )
            
            if self.config.enable_clip and self.clip_embedder:
                futures["clip"] = self.executor.submit(
                    self._safe_clip_process, image, image_id
                )
            
            # Collect results with shorter timeout for streaming
            timeout = self.config.timeout_seconds / 2  # Shorter timeout for streaming
            
            for component, future in futures.items():
                try:
                    start_time = time.time()
                    result = future.result(timeout=timeout)
                    component_times[component] = (time.time() - start_time) * 1000
                    
                    if component == "vlm":
                        vlm_result = result
                    elif component == "clip":
                        embedding_result, similar_results = result
                        
                except Exception as e:
                    self.logger.warning(f"{component} processing failed in streaming: {e}")
                    component_times[component] = 0.0
        
        return detection_result, vlm_result, embedding_result, similar_results, component_times
    
    def _process_batch_parallel(
        self,
        images: List[Union[np.ndarray, Image.Image, str, Path]],
        image_ids: List[str],
        priority: ProcessingPriority
    ) -> List[PipelineResult]:
        """Process batch in parallel."""
        futures = []
        for image, image_id in zip(images, image_ids):
            future = self.executor.submit(self.process_image, image, image_id, priority)
            futures.append(future)
        
        results = []
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                self.logger.error(f"Batch processing item failed: {e}")
        
        return results
    
    def _process_batch_sequential(
        self,
        images: List[Union[np.ndarray, Image.Image, str, Path]],
        image_ids: List[str],
        priority: ProcessingPriority
    ) -> List[PipelineResult]:
        """Process batch sequentially."""
        results = []
        for image, image_id in zip(images, image_ids):
            try:
                result = self.process_image(image, image_id, priority)
                results.append(result)
            except Exception as e:
                self.logger.error(f"Batch processing item failed: {e}")
        return results
    
    def _safe_yolo_detect(self, image, image_id) -> Optional[DetectionResult]:
        """Safe YOLO detection with error handling."""
        try:
            return self.yolo_detector.detect(image, image_id)
        except Exception as e:
            self.logger.warning(f"YOLO detection error: {e}")
            return None
    
    def _safe_vlm_analyze(self, image, image_id, custom_prompt, detections=None) -> Optional[VLMAnalysisResult]:
        """Safe VLM analysis with error handling."""
        try:
            return self.vlm_analyzer.analyze_frame(
                image, AnalysisType.SECURITY, detections, image_id, custom_prompt
            )
        except Exception as e:
            self.logger.warning(f"VLM analysis error: {e}")
            return None
    
    def _safe_clip_process(self, image, image_id) -> Tuple[Optional[EmbeddingResult], List[SearchResult]]:
        """Safe CLIP processing with error handling."""
        try:
            embedding_result = self.clip_embedder.embed_image(image, image_id)
            similar_results = self.clip_embedder.search(
                embedding_result.embedding,
                top_k=5,
                similarity_threshold=self.config.similarity_threshold
            )
            return embedding_result, similar_results
        except Exception as e:
            self.logger.warning(f"CLIP processing error: {e}")
            return None, []
    
    def _fuse_results(
        self,
        detection_result: Optional[DetectionResult],
        vlm_result: Optional[VLMAnalysisResult],
        embedding_result: Optional[EmbeddingResult]
    ) -> Tuple[float, str, List[str], List[str]]:
        """Fuse results from all models into unified insights."""
        combined_confidence = 0.0
        alert_level = "none"
        key_findings = []
        recommendations = []
        
        # Combine confidence scores
        confidences = []
        
        if detection_result and detection_result.detections:
            avg_detection_conf = sum(d.confidence for d in detection_result.detections) / len(detection_result.detections)
            confidences.append(avg_detection_conf)
            key_findings.append(f"{len(detection_result.detections)} objects detected")
        
        if vlm_result:
            confidences.append(vlm_result.confidence_score)
            if vlm_result.security_analysis:
                threat_level = vlm_result.security_analysis.threat_level.value
                alert_level = max(alert_level, threat_level, key=lambda x: {"none": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}.get(x, 0))
                key_findings.extend(vlm_result.security_analysis.suspicious_activities)
                recommendations.extend(vlm_result.security_analysis.security_recommendations)
        
        if confidences:
            combined_confidence = sum(confidences) / len(confidences)
        
        # Generate intelligent recommendations
        if alert_level in ["high", "critical"]:
            recommendations.append("Immediate security attention required")
            recommendations.append("Notify security personnel")
        elif alert_level == "medium":
            recommendations.append("Continue monitoring")
            recommendations.append("Review similar incidents")
        
        return combined_confidence, alert_level, key_findings, recommendations
    
    def _notify_callbacks(self, result: PipelineResult) -> None:
        """Notify all registered callbacks."""
        # Notify result callbacks
        for callback in self.result_callbacks:
            try:
                callback(result)
            except Exception as e:
                self.logger.warning(f"Result callback failed: {e}")
        
        # Notify alert callbacks if security alert
        if result.has_security_alert():
            alert_summary = result.get_alert_summary()
            for callback in self.alert_callbacks:
                try:
                    callback(alert_summary)
                except Exception as e:
                    self.logger.warning(f"Alert callback failed: {e}")
    
    def _get_enabled_models(self) -> List[str]:
        """Get list of enabled models."""
        enabled = []
        if self.config.enable_yolo:
            enabled.append("YOLOv10")
        if self.config.enable_vlm:
            enabled.append("VLM")
        if self.config.enable_clip:
            enabled.append("CLIP")
        return enabled


if __name__ == "__main__":
    # Test detection pipeline
    print("🔄 Testing Detection Pipeline...")
    
    # Create configurations
    yolo_config = DetectionConfig(confidence_threshold=0.6, device="cpu")
    vlm_config = AnalysisConfig(device="cpu")
    clip_config = EmbeddingConfig(device="cpu")
    
    pipeline_config = PipelineConfig(
        yolo_config=yolo_config,
        vlm_config=vlm_config,
        clip_config=clip_config,
        mode=PipelineMode.PARALLEL,
        max_workers=2
    )
    
    # Initialize pipeline
    pipeline = DetectionPipeline(pipeline_config)
    
    try:
        # Initialize models
        print("Initializing models...")
        success = pipeline.initialize_models()
        print(f"Model initialization: {'✅ Success' if success else '❌ Failed'}")
        
        if success:
            # Test single image processing
            print("Testing single image processing...")
            dummy_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
            
            result = pipeline.process_image(dummy_image, "test_image_1")
            
            print(f"✅ Pipeline processing completed:")
            print(f"   Alert level: {result.security_alert_level}")
            print(f"   Combined confidence: {result.combined_confidence:.2f}")
            print(f"   Key findings: {len(result.key_findings)}")
            print(f"   Processing time: {result.total_processing_time_ms:.1f}ms")
            print(f"   Component times: {result.component_times}")
            
            # Test batch processing
            print("\nTesting batch processing...")
            images = [dummy_image, dummy_image]
            image_ids = ["batch_1", "batch_2"]
            
            batch_results = pipeline.process_batch(images, image_ids)
            print(f"✅ Batch processing: {len(batch_results)} results")
            
            # Test performance metrics
            print("\nTesting performance metrics...")
            metrics = pipeline.get_performance_metrics()
            print(f"📊 Performance: {metrics['processing_stats']['total_processed']} images processed")
            print(f"   Success rate: {metrics['success_rate']:.1%}")
            print(f"   Average time: {metrics['average_processing_time_ms']:.1f}ms")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise
    
    finally:
        pipeline.cleanup()
    
    print("✅ Detection pipeline testing completed!")