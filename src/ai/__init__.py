"""
AI Components module for Drone Security Agent.

This module provides AI model integrations including YOLOv10 for object detection,
Vision Language Models for frame analysis, and CLIP for semantic embeddings.

Key Components:
- YOLOv10 object detection with performance optimization
- Vision Language Model integration for intelligent analysis
- CLIP embeddings for semantic search and indexing
- Unified detection pipeline with model coordination
- Performance monitoring and resource management
"""

from .yolo_detector import YOLOv10Detector, DetectionConfig, Detection, DetectionResult, YOLOVersion
from .vlm_analyzer import VLMAnalyzer, AnalysisConfig, VLMAnalysisResult, AnalysisType, VLMModel, ThreatLevel
from .clip_embedder import CLIPEmbedder, EmbeddingConfig, EmbeddingResult, SearchResult, CLIPModelType
from .detection_pipeline import DetectionPipeline, PipelineConfig, PipelineResult, PipelineMode
from .model_manager import ModelManager, ModelStatus, PerformanceMetrics, SystemResources

__all__ = [
    # Core AI Components
    "YOLOv10Detector",
    "VLMAnalyzer", 
    "CLIPEmbedder",
    "DetectionPipeline",
    "ModelManager",
    
    # Configuration Classes
    "DetectionConfig",
    "AnalysisConfig",
    "EmbeddingConfig", 
    "PipelineConfig",
    
    # Result Classes
    "Detection",
    "DetectionResult",
    "VLMAnalysisResult",
    "EmbeddingResult",
    "SearchResult",
    "PipelineResult",
    "PerformanceMetrics",
    "SystemResources",
    
    # Enums
    "YOLOVersion",
    "VLMModel",
    "CLIPModelType",
    "AnalysisType",
    "ThreatLevel",
    "PipelineMode",
    "ModelStatus"
]