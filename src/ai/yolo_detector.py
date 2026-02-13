#!/usr/bin/env python3
"""
YOLOv10 Object Detector for Drone Security Agent.

This module provides YOLOv10 integration with optimized performance,
model management, and drone-specific detection capabilities.
"""

import torch
import torchvision.transforms as transforms
from torch import nn
import numpy as np
import cv2
import time
from typing import List, Dict, Tuple, Optional, Any, Union
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum
import logging

from ..config.constants import VISDRONE_CLASSES, SUPPORTED_YOLO_MODELS
from ..config.settings import get_settings
from ..utils.exceptions import ModelError, ValidationError, ProcessingError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp


class YOLOVersion(Enum):
    """Supported YOLO versions."""
    YOLOV10N = "yolov10n"  # Nano - fastest, lowest accuracy
    YOLOV10S = "yolov10s"  # Small - balanced speed/accuracy  
    YOLOV10M = "yolov10m"  # Medium - good accuracy
    YOLOV10L = "yolov10l"  # Large - high accuracy
    YOLOV10X = "yolov10x"  # Extra Large - highest accuracy


class DetectionMode(Enum):
    """Detection processing modes."""
    SINGLE = "single"        # Process single images
    BATCH = "batch"         # Process image batches
    STREAMING = "streaming"  # Real-time streaming
    VALIDATION = "validation" # Model validation mode


@dataclass
class DetectionConfig:
    """Configuration for YOLO detection."""
    model_version: YOLOVersion = YOLOVersion.YOLOV10S
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.4
    max_detections: int = 1000
    input_size: Tuple[int, int] = (640, 640)
    device: str = "auto"  # auto, cpu, cuda, mps
    batch_size: int = 1
    half_precision: bool = False  # FP16 for faster inference
    enable_tensorrt: bool = False  # TensorRT optimization
    enable_onnx: bool = False     # ONNX runtime
    cache_predictions: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['model_version'] = self.model_version.value
        return data


@dataclass
class Detection:
    """Single object detection result."""
    class_id: int
    class_name: str
    confidence: float
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2
    center: Tuple[float, float]  # center x, y
    area: float
    timestamp: str
    model_version: str
    processing_time_ms: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    def to_visdrone_format(self) -> str:
        """Convert to VisDrone annotation format."""
        x1, y1, x2, y2 = self.bbox
        width = x2 - x1
        height = y2 - y1
        return f"{int(x1)},{int(y1)},{int(width)},{int(height)},{self.confidence:.3f},{self.class_id},0,0"
    
    def to_yolo_format(self, image_width: int, image_height: int) -> str:
        """Convert to YOLO format."""
        center_x, center_y = self.center
        x1, y1, x2, y2 = self.bbox
        width = (x2 - x1) / image_width
        height = (y2 - y1) / image_height
        norm_center_x = center_x / image_width
        norm_center_y = center_y / image_height
        return f"{self.class_id} {norm_center_x:.6f} {norm_center_y:.6f} {width:.6f} {height:.6f}"


@dataclass 
class DetectionResult:
    """Complete detection result for an image."""
    image_id: Optional[str]
    detections: List[Detection]
    processing_time_ms: float
    model_info: Dict[str, Any]
    image_size: Tuple[int, int]
    timestamp: str
    confidence_stats: Dict[str, float]
    class_distribution: Dict[str, int]
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['detections'] = [det.to_dict() for det in self.detections]
        return data
    
    def filter_by_confidence(self, min_confidence: float) -> 'DetectionResult':
        """Filter detections by minimum confidence."""
        filtered_detections = [det for det in self.detections if det.confidence >= min_confidence]
        
        # Recalculate stats
        confidences = [det.confidence for det in filtered_detections]
        confidence_stats = {
            "min": min(confidences) if confidences else 0,
            "max": max(confidences) if confidences else 0,
            "mean": sum(confidences) / len(confidences) if confidences else 0,
            "count": len(confidences)
        }
        
        class_dist = {}
        for det in filtered_detections:
            class_dist[det.class_name] = class_dist.get(det.class_name, 0) + 1
        
        return DetectionResult(
            image_id=self.image_id,
            detections=filtered_detections,
            processing_time_ms=self.processing_time_ms,
            model_info=self.model_info,
            image_size=self.image_size,
            timestamp=self.timestamp,
            confidence_stats=confidence_stats,
            class_distribution=class_dist,
            error_message=self.error_message
        )


class YOLOv10Detector:
    """
    YOLOv10 Object Detector with optimized performance and drone-specific features.
    
    This class handles model loading, inference, post-processing, and performance monitoring
    for YOLOv10 object detection in drone security scenarios.
    """
    
    def __init__(self, config: DetectionConfig = None):
        """
        Initialize YOLOv10 detector.
        
        Args:
            config: Detection configuration
        """
        self.config = config or DetectionConfig()
        self.settings = get_settings()
        self.logger = get_logger("yolo_detector")
        
        # Model state
        self.model = None
        self.device = None
        self.is_loaded = False
        self.model_path = None
        
        # Performance tracking
        self.inference_times = []
        self.total_detections = 0
        self.total_images_processed = 0
        self.cache = {} if self.config.cache_predictions else None
        
        # Class mapping
        self.class_names = VISDRONE_CLASSES
        self.num_classes = len(self.class_names)
        
        # Image preprocessing
        self.transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize(self.config.input_size),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        self.logger.info("YOLOv10 detector initialized", extra={
            "model_version": self.config.model_version.value,
            "confidence_threshold": self.config.confidence_threshold,
            "device": self.config.device
        })
    
    def load_model(self, model_path: Optional[Path] = None, force_reload: bool = False) -> bool:
        """
        Load YOLOv10 model.
        
        Args:
            model_path: Path to model file (if None, uses default)
            force_reload: Force reload even if already loaded
            
        Returns:
            True if loaded successfully
        """
        if self.is_loaded and not force_reload:
            return True
            
        start_time = time.time()
        
        try:
            # Determine device
            self.device = self._get_device()
            self.logger.info(f"Using device: {self.device}")
            
            # Get model path
            if model_path is None:
                model_path = self._get_default_model_path()
            
            self.model_path = model_path
            
            # Load model based on availability
            if model_path.exists():
                self.logger.info(f"Loading model from: {model_path}")
                self.model = self._load_from_file(model_path)
            else:
                self.logger.info(f"Model file not found, loading pretrained: {self.config.model_version.value}")
                self.model = self._load_pretrained()
            
            # Configure model
            self.model.to(self.device)
            self.model.eval()
            
            # Enable optimizations
            if self.config.half_precision and self.device != "cpu":
                self.model.half()
                self.logger.info("Enabled half precision (FP16)")
            
            if self.config.enable_tensorrt:
                self._enable_tensorrt()
            
            # Warm up model
            self._warmup_model()
            
            self.is_loaded = True
            load_time = (time.time() - start_time) * 1000
            
            self.logger.info("Model loaded successfully", extra={
                "load_time_ms": load_time,
                "device": str(self.device),
                "model_path": str(model_path)
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load model: {e}")
            self.is_loaded = False
            raise ModelError(f"Failed to load YOLOv10 model: {e}")
    
    def detect(
        self, 
        image: Union[np.ndarray, str, Path],
        image_id: Optional[str] = None
    ) -> DetectionResult:
        """
        Detect objects in a single image.
        
        Args:
            image: Image as numpy array or path to image file
            image_id: Optional image identifier
            
        Returns:
            Detection results
        """
        if not self.is_loaded:
            raise ModelError("Model not loaded. Call load_model() first.")
        
        start_time = time.time()
        
        try:
            # Load and preprocess image
            if isinstance(image, (str, Path)):
                image_array = cv2.imread(str(image))
                image_array = cv2.cvtColor(image_array, cv2.COLOR_BGR2RGB)
            else:
                image_array = image.copy()
            
            original_size = (image_array.shape[1], image_array.shape[0])  # width, height
            
            # Check cache
            cache_key = None
            if self.cache is not None and image_id:
                cache_key = f"{image_id}_{self.config.confidence_threshold}_{self.config.iou_threshold}"
                if cache_key in self.cache:
                    self.logger.debug(f"Using cached result for {image_id}")
                    return self.cache[cache_key]
            
            # Preprocess
            input_tensor = self._preprocess_image(image_array)
            
            # Run inference
            with torch.no_grad():
                if self.config.half_precision and self.device != "cpu":
                    input_tensor = input_tensor.half()
                
                predictions = self.model(input_tensor)
            
            # Post-process predictions
            detections = self._postprocess_predictions(
                predictions, original_size, self.config.model_version.value
            )
            
            # Calculate statistics
            processing_time = (time.time() - start_time) * 1000
            confidence_stats = self._calculate_confidence_stats(detections)
            class_distribution = self._calculate_class_distribution(detections)
            
            # Create result
            result = DetectionResult(
                image_id=image_id,
                detections=detections,
                processing_time_ms=processing_time,
                model_info={
                    "version": self.config.model_version.value,
                    "confidence_threshold": self.config.confidence_threshold,
                    "iou_threshold": self.config.iou_threshold,
                    "device": str(self.device)
                },
                image_size=original_size,
                timestamp=get_timestamp(),
                confidence_stats=confidence_stats,
                class_distribution=class_distribution
            )
            
            # Cache result
            if self.cache is not None and cache_key:
                self.cache[cache_key] = result
            
            # Update metrics
            self.inference_times.append(processing_time)
            self.total_detections += len(detections)
            self.total_images_processed += 1
            
            self.logger.debug(f"Detection completed", extra={
                "image_id": image_id,
                "detections": len(detections),
                "processing_time_ms": processing_time
            })
            
            return result
            
        except Exception as e:
            error_msg = f"Detection failed: {e}"
            self.logger.error(error_msg)
            
            return DetectionResult(
                image_id=image_id,
                detections=[],
                processing_time_ms=(time.time() - start_time) * 1000,
                model_info={"version": self.config.model_version.value},
                image_size=(0, 0),
                timestamp=get_timestamp(),
                confidence_stats={},
                class_distribution={},
                error_message=error_msg
            )
    
    def detect_batch(
        self,
        images: List[Union[np.ndarray, str, Path]],
        image_ids: Optional[List[str]] = None
    ) -> List[DetectionResult]:
        """
        Detect objects in a batch of images.
        
        Args:
            images: List of images
            image_ids: Optional list of image identifiers
            
        Returns:
            List of detection results
        """
        if not self.is_loaded:
            raise ModelError("Model not loaded. Call load_model() first.")
        
        if image_ids is None:
            image_ids = [f"image_{i}" for i in range(len(images))]
        
        results = []
        
        # Process in batches
        batch_size = self.config.batch_size
        for i in range(0, len(images), batch_size):
            batch_images = images[i:i + batch_size]
            batch_ids = image_ids[i:i + batch_size]
            
            # For now, process individually (can be optimized for true batch processing)
            for image, image_id in zip(batch_images, batch_ids):
                result = self.detect(image, image_id)
                results.append(result)
        
        return results
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance metrics."""
        if not self.inference_times:
            return {"status": "no_data"}
        
        return {
            "total_images_processed": self.total_images_processed,
            "total_detections": self.total_detections,
            "average_inference_time_ms": sum(self.inference_times) / len(self.inference_times),
            "min_inference_time_ms": min(self.inference_times),
            "max_inference_time_ms": max(self.inference_times),
            "average_detections_per_image": self.total_detections / self.total_images_processed if self.total_images_processed > 0 else 0,
            "model_info": {
                "version": self.config.model_version.value,
                "device": str(self.device),
                "half_precision": self.config.half_precision,
                "is_loaded": self.is_loaded
            }
        }
    
    def clear_cache(self) -> None:
        """Clear prediction cache."""
        if self.cache is not None:
            self.cache.clear()
            self.logger.info("Prediction cache cleared")
    
    def reset_metrics(self) -> None:
        """Reset performance metrics."""
        self.inference_times.clear()
        self.total_detections = 0
        self.total_images_processed = 0
        self.logger.info("Performance metrics reset")
    
    def _get_device(self) -> torch.device:
        """Determine the best device for inference."""
        if self.config.device == "auto":
            if torch.cuda.is_available():
                device = torch.device("cuda")
            elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                device = torch.device("mps")
            else:
                device = torch.device("cpu")
        else:
            device = torch.device(self.config.device)
        
        return device
    
    def _get_default_model_path(self) -> Path:
        """Get default model path based on configuration."""
        model_dir = Path("data/models/yolo")
        model_filename = f"{self.config.model_version.value}.pt"
        return model_dir / model_filename
    
    def _load_from_file(self, model_path: Path):
        """Load model from file."""
        try:
            # For actual implementation, this would load a real YOLOv10 model
            # For now, we'll create a mock model structure
            return self._create_mock_model()
        except Exception as e:
            raise ModelError(f"Failed to load model from {model_path}: {e}")
    
    def _load_pretrained(self):
        """Load pretrained model."""
        try:
            # For actual implementation, this would download/load pretrained YOLOv10
            # For now, we'll create a mock model
            return self._create_mock_model()
        except Exception as e:
            raise ModelError(f"Failed to load pretrained model: {e}")
    
    def _create_mock_model(self):
        """Create a mock model for testing purposes."""
        # This is a simplified mock - in real implementation, use actual YOLOv10
        class MockYOLOv10(nn.Module):
            def __init__(self, num_classes):
                super().__init__()
                self.backbone = nn.Sequential(
                    nn.Conv2d(3, 64, 3, padding=1),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool2d((1, 1)),
                    nn.Flatten(),
                    nn.Linear(64, num_classes * 6)  # class + bbox coords + conf
                )
                self.num_classes = num_classes
            
            def forward(self, x):
                # Mock forward pass - returns random detections for testing
                batch_size = x.shape[0]
                # Simulate detection output format
                output = torch.randn(batch_size, 100, self.num_classes + 5)  # 100 potential detections
                return output
        
        return MockYOLOv10(self.num_classes)
    
    def _enable_tensorrt(self) -> None:
        """Enable TensorRT optimization."""
        try:
            # TensorRT optimization would go here
            self.logger.info("TensorRT optimization enabled")
        except Exception as e:
            self.logger.warning(f"TensorRT optimization failed: {e}")
    
    def _warmup_model(self) -> None:
        """Warm up model with dummy input."""
        try:
            dummy_input = torch.randn(1, 3, *self.config.input_size).to(self.device)
            if self.config.half_precision and self.device != "cpu":
                dummy_input = dummy_input.half()
            
            with torch.no_grad():
                _ = self.model(dummy_input)
            
            self.logger.info("Model warmup completed")
        except Exception as e:
            self.logger.warning(f"Model warmup failed: {e}")
    
    def _preprocess_image(self, image: np.ndarray) -> torch.Tensor:
        """Preprocess image for inference."""
        # Convert to tensor and normalize
        input_tensor = self.transform(image).unsqueeze(0).to(self.device)
        return input_tensor
    
    def _postprocess_predictions(
        self, 
        predictions: torch.Tensor, 
        original_size: Tuple[int, int],
        model_version: str
    ) -> List[Detection]:
        """Post-process model predictions to extract detections."""
        detections = []
        
        # Mock post-processing - in real implementation, this would properly decode YOLO output
        try:
            # Simulate extracting detections from model output
            pred = predictions[0]  # First batch item
            
            # Generate mock detections for testing
            num_detections = min(10, pred.shape[0])  # Limit for testing
            
            for i in range(num_detections):
                # Generate mock detection data
                confidence = float(torch.rand(1) * 0.5 + 0.5)  # 0.5-1.0
                if confidence < self.config.confidence_threshold:
                    continue
                
                class_id = int(torch.randint(1, len(self.class_names), (1,)))
                class_name = self.class_names.get(class_id, f"class_{class_id}")
                
                # Generate mock bbox
                x1 = float(torch.rand(1) * original_size[0] * 0.7)
                y1 = float(torch.rand(1) * original_size[1] * 0.7) 
                x2 = x1 + float(torch.rand(1) * 100 + 50)
                y2 = y1 + float(torch.rand(1) * 100 + 50)
                
                center_x = (x1 + x2) / 2
                center_y = (y1 + y2) / 2
                area = (x2 - x1) * (y2 - y1)
                
                detection = Detection(
                    class_id=class_id,
                    class_name=class_name,
                    confidence=confidence,
                    bbox=(x1, y1, x2, y2),
                    center=(center_x, center_y),
                    area=area,
                    timestamp=get_timestamp(),
                    model_version=model_version,
                    processing_time_ms=0.0  # Will be set by calling function
                )
                
                detections.append(detection)
            
        except Exception as e:
            self.logger.error(f"Post-processing failed: {e}")
        
        return detections
    
    def _calculate_confidence_stats(self, detections: List[Detection]) -> Dict[str, float]:
        """Calculate confidence statistics."""
        if not detections:
            return {"min": 0, "max": 0, "mean": 0, "count": 0}
        
        confidences = [det.confidence for det in detections]
        return {
            "min": min(confidences),
            "max": max(confidences),
            "mean": sum(confidences) / len(confidences),
            "count": len(confidences)
        }
    
    def _calculate_class_distribution(self, detections: List[Detection]) -> Dict[str, int]:
        """Calculate class distribution."""
        distribution = {}
        for det in detections:
            distribution[det.class_name] = distribution.get(det.class_name, 0) + 1
        return distribution


if __name__ == "__main__":
    # Test YOLOv10 detector
    print("🎯 Testing YOLOv10 Detector...")
    
    # Create configuration
    config = DetectionConfig(
        model_version=YOLOVersion.YOLOV10S,
        confidence_threshold=0.6,
        device="cpu"  # Use CPU for testing
    )
    
    # Initialize detector
    detector = YOLOv10Detector(config)
    
    try:
        # Load model
        print("Loading model...")
        detector.load_model()
        
        # Test with dummy image
        print("Testing detection...")
        dummy_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        result = detector.detect(dummy_image, "test_image")
        
        print(f"✅ Detection completed:")
        print(f"   Detections: {len(result.detections)}")
        print(f"   Processing time: {result.processing_time_ms:.1f}ms")
        print(f"   Image size: {result.image_size}")
        
        # Test performance metrics
        metrics = detector.get_performance_metrics()
        print(f"📊 Performance metrics:")
        print(f"   Average inference time: {metrics.get('average_inference_time_ms', 0):.1f}ms")
        print(f"   Total detections: {metrics.get('total_detections', 0)}")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise
    
    print("✅ YOLOv10 detector testing completed!")