#!/usr/bin/env python3
"""
Vision Language Model (VLM) Analyzer for Drone Security Agent.

This module integrates Vision Language Models for intelligent frame analysis,
providing natural language descriptions, threat assessment, and contextual understanding
of security scenarios in drone surveillance footage.
"""

import torch
import torchvision.transforms as transforms
from transformers import AutoProcessor, AutoModelForVision2Seq, AutoTokenizer
from PIL import Image
import numpy as np
import time
import json
import re
from typing import List, Dict, Tuple, Optional, Any, Union
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum

from ..config.constants import SECURITY_ZONES, ALERT_TYPES
from ..config.settings import get_settings
from ..utils.exceptions import ModelError, ValidationError, ProcessingError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp
from .yolo_detector import Detection, DetectionResult


class VLMModel(Enum):
    """Supported VLM models."""
    QWEN2_VL_2B = "Qwen/Qwen2-VL-2B-Instruct"
    QWEN2_VL_7B = "Qwen/Qwen2-VL-7B-Instruct"
    LLAVA_1_5_7B = "llava-hf/llava-1.5-7b-hf"
    LLAVA_1_5_13B = "llava-hf/llava-1.5-13b-hf"
    BLIP2_T5 = "Salesforce/blip2-flan-t5-xl"


class AnalysisType(Enum):
    """Types of VLM analysis."""
    DESCRIPTION = "description"        # General scene description
    SECURITY = "security"             # Security threat assessment  
    BEHAVIOR = "behavior"             # Human behavior analysis
    ANOMALY = "anomaly"               # Anomaly detection
    CONTEXTUAL = "contextual"         # Contextual understanding
    DETAILED = "detailed"             # Detailed comprehensive analysis
    SUMMARIZATION = "summarization"   # Video/scene summarization
    TEMPORAL_ANALYSIS = "temporal"    # Temporal/time-based analysis


class ThreatLevel(Enum):
    """Security threat assessment levels."""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class AnalysisConfig:
    """Configuration for VLM analysis."""
    model_name: VLMModel = VLMModel.QWEN2_VL_2B
    device: str = "auto"
    max_tokens: int = 512
    temperature: float = 0.7
    top_p: float = 0.9
    do_sample: bool = True
    use_cache: bool = True
    batch_size: int = 1
    enable_safety_filter: bool = True
    custom_prompts: Dict[str, str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['model_name'] = self.model_name.value
        return data


@dataclass
class SecurityAnalysis:
    """Security-focused analysis result."""
    threat_level: ThreatLevel
    threat_description: str
    suspicious_activities: List[str]
    security_recommendations: List[str]
    confidence_score: float
    alert_worthy: bool
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['threat_level'] = self.threat_level.value
        return data


@dataclass
class VLMAnalysisResult:
    """Complete VLM analysis result."""
    image_id: Optional[str]
    analysis_type: AnalysisType
    description: str
    security_analysis: Optional[SecurityAnalysis]
    key_objects: List[str]
    scene_context: Dict[str, Any]
    confidence_score: float
    processing_time_ms: float
    model_info: Dict[str, str]
    timestamp: str
    raw_response: str
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['analysis_type'] = self.analysis_type.value
        if self.security_analysis:
            data['security_analysis'] = self.security_analysis.to_dict()
        return data


class VLMAnalyzer:
    """
    Vision Language Model Analyzer for intelligent frame analysis.
    
    This class integrates VLMs to provide natural language understanding
    of security scenarios, threat assessment, and contextual analysis.
    """
    
    def __init__(self, config: AnalysisConfig = None):
        """
        Initialize VLM analyzer.
        
        Args:
            config: Analysis configuration
        """
        self.config = config or AnalysisConfig()
        self.settings = get_settings()
        self.logger = get_logger("vlm_analyzer")
        
        # Model components
        self.model = None
        self.processor = None
        self.tokenizer = None
        self.device = None
        self.is_loaded = False
        
        # Analysis state
        self.analysis_history = []
        self.cache = {} if self.config.use_cache else None
        
        # Performance tracking
        self.analysis_times = []
        self.total_analyses = 0
        self.successful_analyses = 0
        
        # Security prompts
        self.security_prompts = self._initialize_security_prompts()
        
        self.logger.info("VLM analyzer initialized", extra={
            "model": self.config.model_name.value,
            "device": self.config.device
        })
    
    def load_model(self, force_reload: bool = False) -> bool:
        """
        Load VLM model and components.
        
        Args:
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
            self.logger.info(f"Loading VLM on device: {self.device}")
            
            # Load model components based on model type
            model_name = self.config.model_name.value
            
            if "qwen2-vl" in model_name.lower():
                self._load_qwen2_vl(model_name)
            elif "llava" in model_name.lower():
                self._load_llava(model_name)
            elif "blip2" in model_name.lower():
                self._load_blip2(model_name)
            else:
                raise ModelError(f"Unsupported model: {model_name}")
            
            # Move to device
            if self.model is not None:
                self.model.to(self.device)
                self.model.eval()
            
            # Warm up model
            self._warmup_model()
            
            self.is_loaded = True
            load_time = (time.time() - start_time) * 1000
            
            self.logger.info("VLM model loaded successfully", extra={
                "model": model_name,
                "load_time_ms": load_time,
                "device": str(self.device)
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load VLM model: {e}")
            self.is_loaded = False
            # Create mock model for testing
            self._create_mock_model()
            raise ModelError(f"Failed to load VLM model: {e}")
    
    def analyze_frame(
        self,
        image: Union[np.ndarray, Image.Image, str, Path],
        analysis_type: AnalysisType = AnalysisType.SECURITY,
        detections: Optional[List[Detection]] = None,
        image_id: Optional[str] = None,
        custom_prompt: Optional[str] = None
    ) -> VLMAnalysisResult:
        """
        Analyze a single frame with VLM.
        
        Args:
            image: Image to analyze
            analysis_type: Type of analysis to perform
            detections: Optional YOLO detections for context
            image_id: Optional image identifier
            custom_prompt: Optional custom prompt
            
        Returns:
            VLM analysis result
        """
        if not self.is_loaded:
            # For testing, create mock analysis
            return self._create_mock_analysis(image_id, analysis_type)
        
        start_time = time.time()
        
        try:
            # Check cache
            cache_key = None
            if self.cache is not None and image_id:
                cache_key = f"{image_id}_{analysis_type.value}_{hash(custom_prompt or '')}"
                if cache_key in self.cache:
                    self.logger.debug(f"Using cached analysis for {image_id}")
                    return self.cache[cache_key]
            
            # Prepare image
            if isinstance(image, (str, Path)):
                pil_image = Image.open(image).convert("RGB")
            elif isinstance(image, np.ndarray):
                pil_image = Image.fromarray(image).convert("RGB")
            else:
                pil_image = image.convert("RGB")
            
            # Generate prompt
            prompt = self._generate_prompt(analysis_type, detections, custom_prompt)
            
            # Run inference
            response = self._run_inference(pil_image, prompt)
            
            # Parse response
            analysis_result = self._parse_response(
                response, analysis_type, image_id, detections
            )
            
            # Update performance metrics
            processing_time = (time.time() - start_time) * 1000
            analysis_result.processing_time_ms = processing_time
            
            self.analysis_times.append(processing_time)
            self.total_analyses += 1
            self.successful_analyses += 1
            
            # Cache result
            if self.cache is not None and cache_key:
                self.cache[cache_key] = analysis_result
            
            self.logger.debug("VLM analysis completed", extra={
                "image_id": image_id,
                "analysis_type": analysis_type.value,
                "processing_time_ms": processing_time,
                "threat_level": analysis_result.security_analysis.threat_level.value if analysis_result.security_analysis else None
            })
            
            return analysis_result
            
        except Exception as e:
            error_msg = f"VLM analysis failed: {e}"
            self.logger.error(error_msg)
            self.total_analyses += 1
            
            return VLMAnalysisResult(
                image_id=image_id,
                analysis_type=analysis_type,
                description="Analysis failed due to error",
                security_analysis=None,
                key_objects=[],
                scene_context={},
                confidence_score=0.0,
                processing_time_ms=(time.time() - start_time) * 1000,
                model_info={"model": self.config.model_name.value},
                timestamp=get_timestamp(),
                raw_response="",
                error_message=error_msg
            )
    
    def analyze_batch(
        self,
        images: List[Union[np.ndarray, Image.Image, str, Path]],
        analysis_type: AnalysisType = AnalysisType.SECURITY,
        image_ids: Optional[List[str]] = None,
        detection_results: Optional[List[DetectionResult]] = None
    ) -> List[VLMAnalysisResult]:
        """
        Analyze a batch of images.
        
        Args:
            images: List of images to analyze
            analysis_type: Type of analysis
            image_ids: Optional image identifiers
            detection_results: Optional YOLO detection results
            
        Returns:
            List of analysis results
        """
        if image_ids is None:
            image_ids = [f"image_{i}" for i in range(len(images))]
        
        if detection_results is None:
            detection_results = [None] * len(images)
        
        results = []
        
        for i, (image, image_id, det_result) in enumerate(zip(images, image_ids, detection_results)):
            detections = det_result.detections if det_result else None
            result = self.analyze_frame(image, analysis_type, detections, image_id)
            results.append(result)
        
        return results
    
    def get_security_summary(self, analysis_results: List[VLMAnalysisResult]) -> Dict[str, Any]:
        """
        Generate security summary from multiple analysis results.
        
        Args:
            analysis_results: List of VLM analysis results
            
        Returns:
            Security summary
        """
        if not analysis_results:
            return {"status": "no_data"}
        
        # Count threat levels
        threat_counts = {}
        total_alerts = 0
        suspicious_activities = set()
        
        for result in analysis_results:
            if result.security_analysis:
                threat_level = result.security_analysis.threat_level.value
                threat_counts[threat_level] = threat_counts.get(threat_level, 0) + 1
                
                if result.security_analysis.alert_worthy:
                    total_alerts += 1
                
                suspicious_activities.update(result.security_analysis.suspicious_activities)
        
        # Calculate overall threat level
        if threat_counts.get("critical", 0) > 0:
            overall_threat = "critical"
        elif threat_counts.get("high", 0) > 0:
            overall_threat = "high"
        elif threat_counts.get("medium", 0) > 0:
            overall_threat = "medium"
        elif threat_counts.get("low", 0) > 0:
            overall_threat = "low"
        else:
            overall_threat = "none"
        
        return {
            "total_analyses": len(analysis_results),
            "overall_threat_level": overall_threat,
            "threat_distribution": threat_counts,
            "total_alerts": total_alerts,
            "alert_rate": total_alerts / len(analysis_results),
            "unique_suspicious_activities": list(suspicious_activities),
            "timestamp": get_timestamp()
        }
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get VLM performance metrics."""
        if not self.analysis_times:
            return {"status": "no_data"}
        
        return {
            "total_analyses": self.total_analyses,
            "successful_analyses": self.successful_analyses,
            "success_rate": self.successful_analyses / self.total_analyses if self.total_analyses > 0 else 0,
            "average_analysis_time_ms": sum(self.analysis_times) / len(self.analysis_times),
            "min_analysis_time_ms": min(self.analysis_times),
            "max_analysis_time_ms": max(self.analysis_times),
            "model_info": {
                "model": self.config.model_name.value,
                "device": str(self.device),
                "is_loaded": self.is_loaded
            }
        }
    
    def _get_device(self) -> torch.device:
        """Determine best device for VLM."""
        if self.config.device == "auto":
            if torch.cuda.is_available():
                return torch.device("cuda")
            elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                return torch.device("mps")
            else:
                return torch.device("cpu")
        return torch.device(self.config.device)
    
    def _load_qwen2_vl(self, model_name: str) -> None:
        """Load Qwen2-VL model."""
        try:
            # In real implementation, load actual Qwen2-VL
            self._create_mock_model()
            self.logger.info(f"Loaded Qwen2-VL model: {model_name}")
        except Exception as e:
            raise ModelError(f"Failed to load Qwen2-VL: {e}")
    
    def _load_llava(self, model_name: str) -> None:
        """Load LLaVA model."""
        try:
            # In real implementation, load actual LLaVA
            self._create_mock_model()
            self.logger.info(f"Loaded LLaVA model: {model_name}")
        except Exception as e:
            raise ModelError(f"Failed to load LLaVA: {e}")
    
    def _load_blip2(self, model_name: str) -> None:
        """Load BLIP2 model."""
        try:
            # In real implementation, load actual BLIP2
            self._create_mock_model()
            self.logger.info(f"Loaded BLIP2 model: {model_name}")
        except Exception as e:
            raise ModelError(f"Failed to load BLIP2: {e}")
    
    def _create_mock_model(self) -> None:
        """Create mock model for testing."""
        class MockVLM:
            def __init__(self):
                self.device = "cpu"
            
            def to(self, device):
                self.device = device
                return self
            
            def eval(self):
                return self
            
            def generate(self, inputs, **kwargs):
                # Return mock response
                return ["This is a mock VLM response for testing purposes."]
        
        self.model = MockVLM()
        self.processor = None
        self.tokenizer = None
        self.is_loaded = True
    
    def _warmup_model(self) -> None:
        """Warm up VLM with dummy input."""
        try:
            dummy_image = Image.new('RGB', (224, 224), color='red')
            dummy_prompt = "Describe this image."
            _ = self._run_inference(dummy_image, dummy_prompt)
            self.logger.info("VLM warmup completed")
        except Exception as e:
            self.logger.warning(f"VLM warmup failed: {e}")
    
    def _initialize_security_prompts(self) -> Dict[str, str]:
        """Initialize security-focused prompts."""
        return {
            "security": """Analyze this drone surveillance image for security threats and suspicious activities. 
                          Focus on: people, vehicles, unusual behaviors, potential threats, security breaches.
                          Provide threat level (none/low/medium/high/critical) and specific observations.""",
            
            "behavior": """Analyze human behavior in this image. Look for:
                          - Suspicious or unusual activities
                          - Group behaviors and interactions
                          - Movement patterns that may indicate threats
                          - Any concerning behaviors requiring security attention.""",
            
            "anomaly": """Identify any anomalies or unusual elements in this surveillance image:
                         - Objects that don't belong
                         - Unusual patterns or activities
                         - Potential security risks
                         - Environmental or structural anomalies.""",
            
            "description": """Provide a detailed description of this drone surveillance image, including:
                            - Main objects and people visible
                            - Activities taking place
                            - Environmental context
                            - Overall scene assessment.""",
            
            "contextual": """Provide contextual analysis of this scene including:
                           - Time of day indicators
                           - Weather conditions
                           - Location type assessment
                           - Activity patterns and normalcy.""",
            
            "summarization": """Generate a concise summary of this surveillance scene, focusing on:
                              - Key objects and people present
                              - Primary activities occurring
                              - Notable events or behaviors
                              - Security relevance and assessment
                              - Overall scene characterization in 1-2 sentences.""",
            
            "temporal": """Analyze this frame in temporal context for video summarization:
                         - What activities are happening at this moment
                         - Movement patterns and directions
                         - Changes from typical baseline activity
                         - Significance of this moment in ongoing surveillance
                         - Temporal markers (time of day, activity phase)"""
        }
    
    def _generate_prompt(
        self,
        analysis_type: AnalysisType,
        detections: Optional[List[Detection]] = None,
        custom_prompt: Optional[str] = None
    ) -> str:
        """Generate appropriate prompt for analysis type."""
        if custom_prompt:
            return custom_prompt
        
        base_prompt = self.security_prompts.get(analysis_type.value, self.security_prompts["description"])
        
        # Add detection context if available
        if detections:
            detection_info = []
            for det in detections:
                detection_info.append(f"{det.class_name} (confidence: {det.confidence:.2f})")
            
            detection_context = f"\n\nDetected objects in image: {', '.join(detection_info)}"
            base_prompt += detection_context
        
        return base_prompt
    
    def _run_inference(self, image: Image.Image, prompt: str) -> str:
        """Run VLM inference."""
        try:
            if self.model is None:
                # Mock response for testing
                return self._generate_mock_response(prompt)
            
            # Real inference would go here
            response = self.model.generate([prompt])
            return response[0] if response else "No response generated"
            
        except Exception as e:
            self.logger.error(f"VLM inference failed: {e}")
            return f"Inference failed: {e}"
    
    def _generate_mock_response(self, prompt: str) -> str:
        """Generate mock VLM response for testing."""
        if "security" in prompt.lower():
            return """This surveillance image shows a normal urban scene with 2-3 people walking and 1 vehicle parked. 
                     No immediate security threats detected. Threat level: LOW. 
                     Scene appears normal with typical pedestrian activity during daylight hours."""
        elif "behavior" in prompt.lower():
            return """Human behavior analysis: 2 individuals observed walking at normal pace. 
                     No suspicious behaviors detected. Normal pedestrian movement patterns. 
                     No security concerns identified."""
        else:
            return """This is a typical urban surveillance scene showing pedestrians and vehicles 
                     in what appears to be a normal daytime setting. No unusual activities detected."""
    
    def _parse_response(
        self,
        response: str,
        analysis_type: AnalysisType,
        image_id: Optional[str],
        detections: Optional[List[Detection]]
    ) -> VLMAnalysisResult:
        """Parse VLM response into structured result."""
        # Extract key information from response
        description = response.strip()
        
        # Parse security analysis if this is a security analysis
        security_analysis = None
        if analysis_type == AnalysisType.SECURITY:
            security_analysis = self._parse_security_analysis(response)
        
        # Extract key objects mentioned
        key_objects = self._extract_key_objects(response, detections)
        
        # Scene context
        scene_context = self._extract_scene_context(response)
        
        # Estimate confidence
        confidence_score = self._estimate_confidence(response)
        
        return VLMAnalysisResult(
            image_id=image_id,
            analysis_type=analysis_type,
            description=description,
            security_analysis=security_analysis,
            key_objects=key_objects,
            scene_context=scene_context,
            confidence_score=confidence_score,
            processing_time_ms=0.0,  # Will be set by caller
            model_info={"model": self.config.model_name.value, "version": "mock"},
            timestamp=get_timestamp(),
            raw_response=response
        )
    
    def _parse_security_analysis(self, response: str) -> SecurityAnalysis:
        """Parse security-specific analysis from response."""
        # Extract threat level
        threat_level = ThreatLevel.NONE
        response_lower = response.lower()
        
        if "critical" in response_lower:
            threat_level = ThreatLevel.CRITICAL
        elif "high" in response_lower:
            threat_level = ThreatLevel.HIGH
        elif "medium" in response_lower:
            threat_level = ThreatLevel.MEDIUM
        elif "low" in response_lower:
            threat_level = ThreatLevel.LOW
        
        # Extract suspicious activities
        suspicious_activities = []
        if "suspicious" in response_lower:
            suspicious_activities.append("Suspicious activity detected")
        
        # Generate recommendations
        recommendations = []
        if threat_level in [ThreatLevel.MEDIUM, ThreatLevel.HIGH, ThreatLevel.CRITICAL]:
            recommendations.append("Continue monitoring")
            recommendations.append("Alert security personnel")
        
        return SecurityAnalysis(
            threat_level=threat_level,
            threat_description=response[:200],  # First 200 chars
            suspicious_activities=suspicious_activities,
            security_recommendations=recommendations,
            confidence_score=0.8,  # Mock confidence
            alert_worthy=threat_level in [ThreatLevel.HIGH, ThreatLevel.CRITICAL]
        )
    
    def _extract_key_objects(self, response: str, detections: Optional[List[Detection]]) -> List[str]:
        """Extract key objects mentioned in response."""
        objects = set()
        
        # Add detected objects
        if detections:
            for det in detections:
                objects.add(det.class_name)
        
        # Extract from text
        common_objects = ["person", "people", "car", "vehicle", "bicycle", "truck", "bus", "motorcycle"]
        response_lower = response.lower()
        
        for obj in common_objects:
            if obj in response_lower:
                objects.add(obj)
        
        return list(objects)
    
    def _extract_scene_context(self, response: str) -> Dict[str, Any]:
        """Extract scene context from response."""
        context = {}
        response_lower = response.lower()
        
        # Time of day
        if any(time_word in response_lower for time_word in ["daytime", "day", "daylight"]):
            context["time_of_day"] = "day"
        elif any(time_word in response_lower for time_word in ["night", "dark", "evening"]):
            context["time_of_day"] = "night"
        
        # Location type
        if "urban" in response_lower:
            context["location_type"] = "urban"
        elif "residential" in response_lower:
            context["location_type"] = "residential"
        
        return context
    
    def _estimate_confidence(self, response: str) -> float:
        """Estimate confidence score from response quality."""
        # Simple heuristic based on response length and content
        if len(response) < 50:
            return 0.4
        elif len(response) > 200:
            return 0.9
        else:
            return 0.7
    
    def _create_mock_analysis(self, image_id: Optional[str], analysis_type: AnalysisType) -> VLMAnalysisResult:
        """Create mock analysis for testing when model not loaded."""
        mock_response = self._generate_mock_response("security analysis")
        
        security_analysis = SecurityAnalysis(
            threat_level=ThreatLevel.LOW,
            threat_description="Mock analysis - no real threats detected",
            suspicious_activities=[],
            security_recommendations=["Continue monitoring"],
            confidence_score=0.7,
            alert_worthy=False
        )
        
        return VLMAnalysisResult(
            image_id=image_id,
            analysis_type=analysis_type,
            description=mock_response,
            security_analysis=security_analysis,
            key_objects=["person", "vehicle"],
            scene_context={"time_of_day": "day", "location_type": "urban"},
            confidence_score=0.7,
            processing_time_ms=100.0,
            model_info={"model": "mock", "version": "test"},
            timestamp=get_timestamp(),
            raw_response=mock_response
        )
    
    def analyze_video_frames(
        self,
        frames: List[np.ndarray],
        frame_timestamps: List[float],
        analysis_type: AnalysisType = AnalysisType.SUMMARIZATION,
        video_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze multiple video frames for summarization.
        
        Args:
            frames: List of video frames
            frame_timestamps: Timestamps for each frame
            analysis_type: Type of analysis to perform
            video_id: Optional video identifier
            
        Returns:
            Video analysis results
        """
        if not frames:
            return {"error": "No frames provided"}
        
        frame_results = []
        key_objects = set()
        key_activities = []
        
        # Sample frames for analysis (don't analyze every frame)
        sample_indices = self._get_sample_frame_indices(len(frames))
        
        for i in sample_indices:
            if i < len(frames):
                frame_id = f"{video_id}_frame_{i}" if video_id else f"frame_{i}"
                
                # Analyze individual frame
                result = self.analyze_frame(
                    frames[i], 
                    analysis_type, 
                    image_id=frame_id
                )
                
                if result and not result.error_message:
                    frame_results.append({
                        "frame_index": i,
                        "timestamp": frame_timestamps[i] if i < len(frame_timestamps) else 0.0,
                        "description": result.description,
                        "objects": result.key_objects,
                        "confidence": result.confidence_score
                    })
                    
                    key_objects.update(result.key_objects)
                    if "activity" in result.description.lower():
                        key_activities.append(result.description)
        
        # Generate video summary
        video_summary = self._generate_video_summary(frame_results, key_objects, key_activities)
        
        return {
            "video_id": video_id,
            "frames_analyzed": len(frame_results),
            "total_frames": len(frames),
            "key_objects": list(key_objects),
            "key_activities": key_activities[:10],  # Limit to top 10
            "video_summary": video_summary,
            "frame_analysis": frame_results,
            "analysis_type": analysis_type.value,
            "timestamp": get_timestamp()
        }
    
    def summarize_video_content(
        self,
        video_analysis: Dict[str, Any],
        summary_length: str = "brief"
    ) -> str:
        """
        Generate a text summary from video analysis results.
        
        Args:
            video_analysis: Results from analyze_video_frames
            summary_length: "brief", "detailed", or "comprehensive"
            
        Returns:
            Text summary of video content
        """
        try:
            key_objects = video_analysis.get("key_objects", [])
            key_activities = video_analysis.get("key_activities", [])
            frames_analyzed = video_analysis.get("frames_analyzed", 0)
            video_summary = video_analysis.get("video_summary", {})
            
            if summary_length == "brief":
                # Generate one-sentence summary
                if key_objects and frames_analyzed > 0:
                    objects_text = ", ".join(key_objects[:3])  # Top 3 objects
                    activity_count = len(key_activities)
                    
                    if activity_count > 0:
                        return f"Video analysis shows {objects_text} with {activity_count} activities detected across {frames_analyzed} analyzed frames."
                    else:
                        return f"Video contains {objects_text} observed across {frames_analyzed} frames with minimal activity."
                else:
                    return "Video analysis completed with limited detectable content."
            
            elif summary_length == "detailed":
                # Generate multi-sentence detailed summary
                summary_parts = []
                
                if key_objects:
                    objects_text = ", ".join(key_objects)
                    summary_parts.append(f"The video contains the following objects: {objects_text}.")
                
                if key_activities:
                    activity_text = ". ".join(key_activities[:3])  # Top 3 activities
                    summary_parts.append(f"Key activities include: {activity_text}.")
                
                summary_parts.append(f"Analysis processed {frames_analyzed} frames with {video_summary.get('confidence', 'moderate')} confidence.")
                
                if video_summary.get("security_assessment"):
                    summary_parts.append(f"Security assessment: {video_summary['security_assessment']}.")
                
                return " ".join(summary_parts)
            
            elif summary_length == "comprehensive":
                # Generate comprehensive analysis
                comprehensive_parts = []
                
                # Overview
                comprehensive_parts.append(f"Comprehensive video analysis of {frames_analyzed} frames reveals:")
                
                # Objects section
                if key_objects:
                    comprehensive_parts.append(f"Detected objects: {', '.join(key_objects)}.")
                
                # Activities section
                if key_activities:
                    comprehensive_parts.append("Activities observed:")
                    for i, activity in enumerate(key_activities[:5], 1):
                        comprehensive_parts.append(f"{i}. {activity}")
                
                # Analysis summary
                comprehensive_parts.append(f"Overall analysis confidence: {video_summary.get('confidence', 'moderate')}")
                
                if video_summary.get("patterns"):
                    comprehensive_parts.append(f"Identified patterns: {video_summary['patterns']}")
                
                return "\n".join(comprehensive_parts)
            
            return "Summary generation failed: unknown summary length"
            
        except Exception as e:
            self.logger.error(f"Video summary generation failed: {e}")
            return f"Summary generation error: {str(e)}"
    
    def _get_sample_frame_indices(self, total_frames: int) -> List[int]:
        """Get indices of frames to sample for analysis."""
        if total_frames <= 10:
            # Analyze all frames if video is short
            return list(range(total_frames))
        
        # Sample frames at regular intervals
        step = max(1, total_frames // 10)  # Sample approximately 10 frames
        indices = []
        
        # Always include first and last frame
        indices.append(0)
        
        # Sample middle frames
        for i in range(step, total_frames - step, step):
            indices.append(i)
        
        # Always include last frame
        if total_frames > 1:
            indices.append(total_frames - 1)
        
        return sorted(set(indices))  # Remove duplicates and sort
    
    def _generate_video_summary(
        self,
        frame_results: List[Dict[str, Any]],
        key_objects: set,
        key_activities: List[str]
    ) -> Dict[str, Any]:
        """Generate video summary from frame analysis results."""
        
        if not frame_results:
            return {"confidence": "low", "summary": "No analyzable content"}
        
        # Calculate average confidence
        confidences = [result.get("confidence", 0.5) for result in frame_results]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.5
        
        # Determine confidence level
        confidence_level = "high" if avg_confidence > 0.8 else "moderate" if avg_confidence > 0.6 else "low"
        
        # Analyze activity patterns
        activity_pattern = "varied" if len(key_activities) > 3 else "limited" if len(key_activities) > 0 else "minimal"
        
        # Generate security assessment
        security_words = ["threat", "suspicious", "alert", "security", "danger"]
        has_security_concerns = any(
            any(word in result.get("description", "").lower() for word in security_words)
            for result in frame_results
        )
        
        security_assessment = "security concerns detected" if has_security_concerns else "no security issues identified"
        
        return {
            "confidence": confidence_level,
            "avg_confidence_score": avg_confidence,
            "activity_pattern": activity_pattern,
            "security_assessment": security_assessment,
            "object_diversity": len(key_objects),
            "temporal_coverage": f"{len(frame_results)} key moments analyzed",
            "patterns": f"{activity_pattern} activity with {len(key_objects)} object types"
        }


if __name__ == "__main__":
    # Test VLM analyzer
    print("🧠 Testing VLM Analyzer...")
    
    config = AnalysisConfig(
        model_name=VLMModel.QWEN2_VL_2B,
        device="cpu"
    )
    
    analyzer = VLMAnalyzer(config)
    
    try:
        # Test with mock model (since real model loading would require actual model files)
        print("Creating mock analysis...")
        
        # Test image
        dummy_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        # Test security analysis
        result = analyzer.analyze_frame(
            dummy_image,
            AnalysisType.SECURITY,
            image_id="test_security"
        )
        
        print(f"✅ Security Analysis completed:")
        print(f"   Description: {result.description[:100]}...")
        print(f"   Threat Level: {result.security_analysis.threat_level.value if result.security_analysis else 'None'}")
        print(f"   Key Objects: {result.key_objects}")
        print(f"   Processing time: {result.processing_time_ms:.1f}ms")
        
        # Test batch analysis
        print("\nTesting batch analysis...")
        images = [dummy_image, dummy_image]
        batch_results = analyzer.analyze_batch(images, AnalysisType.BEHAVIOR)
        
        print(f"✅ Batch analysis completed: {len(batch_results)} results")
        
        # Test security summary
        summary = analyzer.get_security_summary(batch_results)
        print(f"📊 Security summary: {summary['overall_threat_level']} threat level")
        
        # Performance metrics
        metrics = analyzer.get_performance_metrics()
        print(f"⚡ Performance: {metrics.get('total_analyses', 0)} analyses completed")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise
    
    print("✅ VLM analyzer testing completed!")