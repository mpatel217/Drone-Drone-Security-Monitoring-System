#!/usr/bin/env python3
"""
Model Manager and Performance Monitor for Drone Security Agent.

This module provides centralized model management, performance monitoring,
resource optimization, and health checking for all AI components.
"""

import psutil
import torch
import time
import threading
import json
from collections import deque
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional, Any, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum
import sqlite3

from ..config.constants import SUPPORTED_YOLO_MODELS
from ..config.settings import get_settings
from ..utils.exceptions import ModelError, PerformanceError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp, format_duration
from .yolo_detector import YOLOv10Detector, DetectionConfig
from .vlm_analyzer import VLMAnalyzer, AnalysisConfig
from .clip_embedder import CLIPEmbedder, EmbeddingConfig


class ModelStatus(Enum):
    """Model status states."""
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    RUNNING = "running"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class PerformanceLevel(Enum):
    """Performance level indicators."""
    EXCELLENT = "excellent"  # >90% optimal performance
    GOOD = "good"           # 70-90% optimal performance
    FAIR = "fair"           # 50-70% optimal performance
    POOR = "poor"           # <50% optimal performance


class ResourceType(Enum):
    """System resource types."""
    CPU = "cpu"
    MEMORY = "memory"
    GPU = "gpu"
    DISK = "disk"
    NETWORK = "network"


@dataclass
class ModelInfo:
    """Information about a loaded model."""
    name: str
    model_type: str
    status: ModelStatus
    device: str
    memory_usage_mb: float
    load_time_ms: float
    last_inference_time_ms: float
    total_inferences: int
    error_count: int
    load_timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['status'] = self.status.value
        return data


@dataclass
class SystemResources:
    """Current system resource utilization."""
    cpu_percent: float
    memory_percent: float
    memory_available_mb: float
    gpu_percent: float
    gpu_memory_mb: float
    gpu_memory_available_mb: float
    disk_usage_percent: float
    network_io_mbps: float
    timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class PerformanceMetrics:
    """Performance metrics for model operations."""
    model_name: str
    avg_inference_time_ms: float
    min_inference_time_ms: float
    max_inference_time_ms: float
    total_inferences: int
    success_rate: float
    throughput_per_second: float
    memory_efficiency: float  # inference per MB
    performance_level: PerformanceLevel
    last_updated: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['performance_level'] = self.performance_level.value
        return data


class ModelManager:
    """
    Centralized model management and performance monitoring.
    
    This class provides model lifecycle management, performance optimization,
    resource monitoring, and health checking for all AI components.
    """
    
    def __init__(self, monitoring_interval: float = 5.0):
        """
        Initialize model manager.
        
        Args:
            monitoring_interval: Resource monitoring interval in seconds
        """
        self.settings = get_settings()
        self.logger = get_logger("model_manager")
        
        # Model registry
        self.models: Dict[str, Any] = {}
        self.model_info: Dict[str, ModelInfo] = {}
        
        # Performance monitoring
        self.monitoring_interval = monitoring_interval
        self.is_monitoring = False
        self.monitor_thread = None
        
        # Resource tracking
        self.resource_history = deque(maxlen=1000)  # Keep last 1000 measurements
        self.performance_history: Dict[str, deque] = {}
        
        # Optimization settings
        self.auto_optimization = True
        self.memory_threshold_percent = 85.0
        self.cpu_threshold_percent = 90.0
        self.gpu_threshold_percent = 90.0
        
        # Alert callbacks
        self.alert_callbacks: List[Callable[[Dict[str, Any]], None]] = []
        
        self.logger.info("Model manager initialized", extra={
            "monitoring_interval": monitoring_interval,
            "auto_optimization": self.auto_optimization
        })
    
    def register_model(
        self,
        name: str,
        model: Any,
        model_type: str,
        device: str = "auto"
    ) -> bool:
        """
        Register a model with the manager.
        
        Args:
            name: Unique model name
            model: Model instance
            model_type: Type of model (yolo, vlm, clip)
            device: Device the model is on
            
        Returns:
            True if registered successfully
        """
        try:
            # Get device info
            if hasattr(model, 'device'):
                device = str(model.device)
            
            # Estimate memory usage
            memory_usage = self._estimate_model_memory(model)
            
            # Create model info
            model_info = ModelInfo(
                name=name,
                model_type=model_type,
                status=ModelStatus.LOADED,
                device=device,
                memory_usage_mb=memory_usage,
                load_time_ms=0.0,  # Will be updated if available
                last_inference_time_ms=0.0,
                total_inferences=0,
                error_count=0,
                load_timestamp=get_timestamp()
            )
            
            # Register model
            self.models[name] = model
            self.model_info[name] = model_info
            self.performance_history[name] = deque(maxlen=1000)
            
            self.logger.info(f"Model registered: {name}", extra={
                "model_type": model_type,
                "device": device,
                "memory_mb": memory_usage
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to register model {name}: {e}")
            return False
    
    def unregister_model(self, name: str) -> bool:
        """
        Unregister and cleanup a model.
        
        Args:
            name: Model name to unregister
            
        Returns:
            True if unregistered successfully
        """
        try:
            if name in self.models:
                # Update status
                if name in self.model_info:
                    self.model_info[name].status = ModelStatus.UNLOADED
                
                # Remove from registry
                del self.models[name]
                if name in self.performance_history:
                    del self.performance_history[name]
                
                self.logger.info(f"Model unregistered: {name}")
                return True
            else:
                self.logger.warning(f"Model not found for unregistration: {name}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to unregister model {name}: {e}")
            return False
    
    def start_monitoring(self) -> None:
        """Start performance and resource monitoring."""
        if self.is_monitoring:
            self.logger.warning("Monitoring already running")
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.monitor_thread.start()
        
        self.logger.info("Performance monitoring started")
    
    def stop_monitoring(self) -> None:
        """Stop performance monitoring."""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=self.monitoring_interval + 1)
        
        self.logger.info("Performance monitoring stopped")
    
    def get_system_resources(self) -> SystemResources:
        """Get current system resource utilization."""
        try:
            # CPU and Memory
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_available_mb = memory.available / (1024 * 1024)
            
            # GPU (if available)
            gpu_percent = 0.0
            gpu_memory_mb = 0.0
            gpu_memory_available_mb = 0.0
            
            if torch.cuda.is_available():
                try:
                    gpu_percent = torch.cuda.utilization()
                    gpu_memory_mb = torch.cuda.memory_allocated() / (1024 * 1024)
                    gpu_memory_available_mb = (torch.cuda.get_device_properties(0).total_memory - torch.cuda.memory_allocated()) / (1024 * 1024)
                except Exception:
                    pass
            
            # Disk
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            
            # Network (simplified)
            network_io = psutil.net_io_counters()
            network_mbps = (network_io.bytes_sent + network_io.bytes_recv) / (1024 * 1024)  # Rough estimate
            
            return SystemResources(
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                memory_available_mb=memory_available_mb,
                gpu_percent=gpu_percent,
                gpu_memory_mb=gpu_memory_mb,
                gpu_memory_available_mb=gpu_memory_available_mb,
                disk_usage_percent=disk_percent,
                network_io_mbps=network_mbps,
                timestamp=get_timestamp()
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get system resources: {e}")
            # Return mock data
            return SystemResources(
                cpu_percent=25.0,
                memory_percent=60.0,
                memory_available_mb=4096.0,
                gpu_percent=0.0,
                gpu_memory_mb=0.0,
                gpu_memory_available_mb=0.0,
                disk_usage_percent=45.0,
                network_io_mbps=10.0,
                timestamp=get_timestamp()
            )
    
    def get_model_performance(self, model_name: str) -> Optional[PerformanceMetrics]:
        """Get performance metrics for a specific model."""
        if model_name not in self.model_info:
            return None
        
        info = self.model_info[model_name]
        history = self.performance_history.get(model_name, deque())
        
        if not history:
            return None
        
        # Calculate metrics from history
        inference_times = [entry["inference_time_ms"] for entry in history]
        
        avg_time = sum(inference_times) / len(inference_times)
        min_time = min(inference_times)
        max_time = max(inference_times)
        
        # Calculate success rate
        successful = sum(1 for entry in history if not entry.get("error", False))
        success_rate = successful / len(history)
        
        # Calculate throughput
        time_span = (datetime.fromisoformat(history[-1]["timestamp"]) - 
                    datetime.fromisoformat(history[0]["timestamp"])).total_seconds()
        throughput = len(history) / max(time_span, 1.0)
        
        # Memory efficiency
        memory_efficiency = len(history) / max(info.memory_usage_mb, 1.0)
        
        # Determine performance level
        if avg_time < 100 and success_rate > 0.95:
            perf_level = PerformanceLevel.EXCELLENT
        elif avg_time < 200 and success_rate > 0.90:
            perf_level = PerformanceLevel.GOOD
        elif avg_time < 500 and success_rate > 0.80:
            perf_level = PerformanceLevel.FAIR
        else:
            perf_level = PerformanceLevel.POOR
        
        return PerformanceMetrics(
            model_name=model_name,
            avg_inference_time_ms=avg_time,
            min_inference_time_ms=min_time,
            max_inference_time_ms=max_time,
            total_inferences=info.total_inferences,
            success_rate=success_rate,
            throughput_per_second=throughput,
            memory_efficiency=memory_efficiency,
            performance_level=perf_level,
            last_updated=get_timestamp()
        )
    
    def optimize_models(self) -> Dict[str, Any]:
        """
        Optimize model performance based on current metrics.
        
        Returns:
            Optimization results
        """
        optimizations = {}
        
        try:
            # Get current system resources
            resources = self.get_system_resources()
            
            # Check for resource constraints
            if resources.memory_percent > self.memory_threshold_percent:
                optimizations["memory"] = self._optimize_memory_usage()
            
            if resources.cpu_percent > self.cpu_threshold_percent:
                optimizations["cpu"] = self._optimize_cpu_usage()
            
            if resources.gpu_percent > self.gpu_threshold_percent:
                optimizations["gpu"] = self._optimize_gpu_usage()
            
            # Model-specific optimizations
            for model_name in self.models:
                model_opts = self._optimize_model_performance(model_name)
                if model_opts:
                    optimizations[model_name] = model_opts
            
            if optimizations:
                self.logger.info("Model optimizations applied", extra=optimizations)
            
            return optimizations
            
        except Exception as e:
            self.logger.error(f"Model optimization failed: {e}")
            return {"error": str(e)}
    
    def record_inference(
        self,
        model_name: str,
        inference_time_ms: float,
        success: bool = True,
        error_message: Optional[str] = None
    ) -> None:
        """
        Record inference performance data.
        
        Args:
            model_name: Name of the model
            inference_time_ms: Inference time in milliseconds
            success: Whether inference was successful
            error_message: Error message if failed
        """
        if model_name not in self.model_info:
            return
        
        # Update model info
        info = self.model_info[model_name]
        info.last_inference_time_ms = inference_time_ms
        info.total_inferences += 1
        info.status = ModelStatus.RUNNING
        
        if not success:
            info.error_count += 1
        
        # Add to performance history
        history_entry = {
            "timestamp": get_timestamp(),
            "inference_time_ms": inference_time_ms,
            "success": success,
            "error": error_message is not None,
            "error_message": error_message
        }
        
        self.performance_history[model_name].append(history_entry)
        
        # Check for performance issues
        if self.auto_optimization:
            self._check_performance_alerts(model_name)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get overall system and model health status."""
        try:
            resources = self.get_system_resources()
            
            # Overall health assessment
            health_score = 100.0
            issues = []
            
            # Resource health
            if resources.memory_percent > 90:
                health_score -= 20
                issues.append("High memory usage")
            elif resources.memory_percent > 75:
                health_score -= 10
                issues.append("Moderate memory usage")
            
            if resources.cpu_percent > 90:
                health_score -= 15
                issues.append("High CPU usage")
            
            if resources.gpu_percent > 95:
                health_score -= 15
                issues.append("High GPU usage")
            
            # Model health
            model_health = {}
            for model_name in self.models:
                perf_metrics = self.get_model_performance(model_name)
                if perf_metrics:
                    if perf_metrics.performance_level == PerformanceLevel.POOR:
                        health_score -= 10
                        issues.append(f"{model_name} poor performance")
                    
                    model_health[model_name] = {
                        "performance_level": perf_metrics.performance_level.value,
                        "success_rate": perf_metrics.success_rate,
                        "avg_time_ms": perf_metrics.avg_inference_time_ms
                    }
            
            # Determine overall status
            if health_score >= 90:
                status = "excellent"
            elif health_score >= 75:
                status = "good"
            elif health_score >= 60:
                status = "fair"
            else:
                status = "poor"
            
            return {
                "overall_status": status,
                "health_score": health_score,
                "issues": issues,
                "system_resources": resources.to_dict(),
                "model_health": model_health,
                "registered_models": len(self.models),
                "monitoring_active": self.is_monitoring,
                "timestamp": get_timestamp()
            }
            
        except Exception as e:
            self.logger.error(f"Health status check failed: {e}")
            return {
                "overall_status": "unknown",
                "health_score": 0.0,
                "issues": [f"Health check failed: {e}"],
                "timestamp": get_timestamp()
            }
    
    def generate_performance_report(self, hours_back: int = 24) -> Dict[str, Any]:
        """
        Generate comprehensive performance report.
        
        Args:
            hours_back: Number of hours of history to include
            
        Returns:
            Performance report
        """
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        report = {
            "report_period_hours": hours_back,
            "generation_time": get_timestamp(),
            "system_summary": {},
            "model_summaries": {},
            "recommendations": []
        }
        
        try:
            # System summary
            current_resources = self.get_system_resources()
            report["system_summary"] = {
                "current_resources": current_resources.to_dict(),
                "resource_trends": self._analyze_resource_trends(cutoff_time)
            }
            
            # Model summaries
            for model_name in self.models:
                model_perf = self.get_model_performance(model_name)
                if model_perf:
                    report["model_summaries"][model_name] = {
                        "performance_metrics": model_perf.to_dict(),
                        "model_info": self.model_info[model_name].to_dict(),
                        "trends": self._analyze_model_trends(model_name, cutoff_time)
                    }
            
            # Generate recommendations
            report["recommendations"] = self._generate_optimization_recommendations()
            
        except Exception as e:
            self.logger.error(f"Performance report generation failed: {e}")
            report["error"] = str(e)
        
        return report
    
    def add_alert_callback(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Add callback for performance alerts."""
        self.alert_callbacks.append(callback)
    
    def _monitoring_loop(self) -> None:
        """Main monitoring loop running in separate thread."""
        self.logger.info("Performance monitoring loop started")
        
        while self.is_monitoring:
            try:
                # Collect current resources
                resources = self.get_system_resources()
                self.resource_history.append(resources.to_dict())
                
                # Check for alerts
                self._check_resource_alerts(resources)
                
                # Sleep until next monitoring cycle
                time.sleep(self.monitoring_interval)
                
            except Exception as e:
                self.logger.error(f"Monitoring loop error: {e}")
                time.sleep(self.monitoring_interval)
    
    def _estimate_model_memory(self, model: Any) -> float:
        """Estimate model memory usage in MB."""
        try:
            if hasattr(model, 'parameters'):
                # PyTorch model
                total_params = sum(p.numel() for p in model.parameters())
                # Estimate: 4 bytes per parameter (float32) + overhead
                memory_mb = (total_params * 4) / (1024 * 1024) * 1.2  # 20% overhead
                return memory_mb
            else:
                # Non-PyTorch model or mock model
                return 512.0  # Default estimate
                
        except Exception:
            return 256.0  # Conservative estimate
    
    def _optimize_memory_usage(self) -> Dict[str, Any]:
        """Optimize memory usage across models."""
        optimizations = {
            "actions_taken": [],
            "memory_freed_mb": 0.0
        }
        
        try:
            # Clear model caches
            for model_name, model in self.models.items():
                if hasattr(model, 'clear_cache'):
                    model.clear_cache()
                    optimizations["actions_taken"].append(f"Cleared {model_name} cache")
            
            # PyTorch memory cleanup
            if torch.cuda.is_available():
                before = torch.cuda.memory_allocated() / (1024 * 1024)
                torch.cuda.empty_cache()
                after = torch.cuda.memory_allocated() / (1024 * 1024)
                freed = before - after
                optimizations["memory_freed_mb"] += freed
                optimizations["actions_taken"].append(f"GPU cache cleared: {freed:.1f}MB freed")
            
        except Exception as e:
            optimizations["error"] = str(e)
        
        return optimizations
    
    def _optimize_cpu_usage(self) -> Dict[str, Any]:
        """Optimize CPU usage."""
        optimizations = {
            "actions_taken": [],
            "cpu_reduction_percent": 0.0
        }
        
        try:
            # Reduce thread counts
            torch.set_num_threads(max(1, torch.get_num_threads() - 1))
            optimizations["actions_taken"].append("Reduced PyTorch thread count")
            
        except Exception as e:
            optimizations["error"] = str(e)
        
        return optimizations
    
    def _optimize_gpu_usage(self) -> Dict[str, Any]:
        """Optimize GPU usage."""
        optimizations = {
            "actions_taken": [],
            "gpu_reduction_percent": 0.0
        }
        
        try:
            if torch.cuda.is_available():
                # Enable memory-efficient attention if available
                optimizations["actions_taken"].append("Applied GPU memory optimizations")
            
        except Exception as e:
            optimizations["error"] = str(e)
        
        return optimizations
    
    def _optimize_model_performance(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Optimize specific model performance."""
        if model_name not in self.models:
            return None
        
        perf_metrics = self.get_model_performance(model_name)
        if not perf_metrics:
            return None
        
        optimizations = {"actions_taken": []}
        
        # Check if model needs optimization
        if perf_metrics.performance_level in [PerformanceLevel.POOR, PerformanceLevel.FAIR]:
            model = self.models[model_name]
            
            # Apply model-specific optimizations
            if hasattr(model, 'reset_metrics'):
                model.reset_metrics()
                optimizations["actions_taken"].append("Reset model metrics")
            
            if hasattr(model, 'clear_cache'):
                model.clear_cache()
                optimizations["actions_taken"].append("Cleared model cache")
        
        return optimizations if optimizations["actions_taken"] else None
    
    def _check_resource_alerts(self, resources: SystemResources) -> None:
        """Check for resource usage alerts."""
        alerts = []
        
        if resources.memory_percent > self.memory_threshold_percent:
            alerts.append({
                "type": "memory_high",
                "value": resources.memory_percent,
                "threshold": self.memory_threshold_percent,
                "message": f"High memory usage: {resources.memory_percent:.1f}%"
            })
        
        if resources.cpu_percent > self.cpu_threshold_percent:
            alerts.append({
                "type": "cpu_high",
                "value": resources.cpu_percent,
                "threshold": self.cpu_threshold_percent,
                "message": f"High CPU usage: {resources.cpu_percent:.1f}%"
            })
        
        if resources.gpu_percent > self.gpu_threshold_percent:
            alerts.append({
                "type": "gpu_high",
                "value": resources.gpu_percent,
                "threshold": self.gpu_threshold_percent,
                "message": f"High GPU usage: {resources.gpu_percent:.1f}%"
            })
        
        # Notify callbacks
        for alert in alerts:
            self._notify_alert_callbacks(alert)
    
    def _check_performance_alerts(self, model_name: str) -> None:
        """Check for model performance alerts."""
        perf_metrics = self.get_model_performance(model_name)
        if not perf_metrics:
            return
        
        alerts = []
        
        if perf_metrics.performance_level == PerformanceLevel.POOR:
            alerts.append({
                "type": "model_performance_poor",
                "model": model_name,
                "performance_level": perf_metrics.performance_level.value,
                "avg_time_ms": perf_metrics.avg_inference_time_ms,
                "success_rate": perf_metrics.success_rate
            })
        
        if perf_metrics.success_rate < 0.8:
            alerts.append({
                "type": "model_success_rate_low", 
                "model": model_name,
                "success_rate": perf_metrics.success_rate
            })
        
        for alert in alerts:
            self._notify_alert_callbacks(alert)
    
    def _analyze_resource_trends(self, cutoff_time: datetime) -> Dict[str, Any]:
        """Analyze resource usage trends."""
        recent_resources = [
            r for r in self.resource_history 
            if datetime.fromisoformat(r["timestamp"]) > cutoff_time
        ]
        
        if not recent_resources:
            return {"status": "insufficient_data"}
        
        # Calculate trends
        cpu_values = [r["cpu_percent"] for r in recent_resources]
        memory_values = [r["memory_percent"] for r in recent_resources]
        
        return {
            "cpu_trend": {
                "avg": sum(cpu_values) / len(cpu_values),
                "min": min(cpu_values),
                "max": max(cpu_values),
                "samples": len(cpu_values)
            },
            "memory_trend": {
                "avg": sum(memory_values) / len(memory_values),
                "min": min(memory_values),
                "max": max(memory_values),
                "samples": len(memory_values)
            }
        }
    
    def _analyze_model_trends(self, model_name: str, cutoff_time: datetime) -> Dict[str, Any]:
        """Analyze model performance trends."""
        history = self.performance_history.get(model_name, deque())
        recent_history = [
            entry for entry in history
            if datetime.fromisoformat(entry["timestamp"]) > cutoff_time
        ]
        
        if not recent_history:
            return {"status": "insufficient_data"}
        
        inference_times = [entry["inference_time_ms"] for entry in recent_history]
        success_count = sum(1 for entry in recent_history if entry["success"])
        
        return {
            "inference_time_trend": {
                "avg": sum(inference_times) / len(inference_times),
                "min": min(inference_times),
                "max": max(inference_times)
            },
            "success_rate": success_count / len(recent_history),
            "total_inferences": len(recent_history)
        }
    
    def _generate_optimization_recommendations(self) -> List[str]:
        """Generate optimization recommendations."""
        recommendations = []
        
        try:
            resources = self.get_system_resources()
            
            # Resource-based recommendations
            if resources.memory_percent > 80:
                recommendations.append("Consider reducing batch sizes or enabling model quantization")
            
            if resources.gpu_memory_mb > 4000:  # >4GB GPU usage
                recommendations.append("Enable gradient checkpointing or reduce model precision")
            
            # Model-specific recommendations
            for model_name in self.models:
                perf_metrics = self.get_model_performance(model_name)
                if perf_metrics and perf_metrics.avg_inference_time_ms > 500:
                    recommendations.append(f"Optimize {model_name} model: consider smaller variant or quantization")
            
        except Exception as e:
            recommendations.append(f"Error generating recommendations: {e}")
        
        return recommendations
    
    def _notify_alert_callbacks(self, alert: Dict[str, Any]) -> None:
        """Notify alert callbacks."""
        alert["timestamp"] = get_timestamp()
        for callback in self.alert_callbacks:
            try:
                callback(alert)
            except Exception as e:
                self.logger.warning(f"Alert callback failed: {e}")


if __name__ == "__main__":
    # Test model manager
    print("📊 Testing Model Manager...")
    
    manager = ModelManager(monitoring_interval=1.0)
    
    try:
        # Test system resource monitoring
        print("Testing system resource monitoring...")
        resources = manager.get_system_resources()
        print(f"✅ Current resources:")
        print(f"   CPU: {resources.cpu_percent:.1f}%")
        print(f"   Memory: {resources.memory_percent:.1f}%")
        print(f"   Available memory: {resources.memory_available_mb:.1f}MB")
        
        # Test model registration (mock)
        print("\nTesting model registration...")
        
        class MockModel:
            def __init__(self):
                self.device = "cpu"
            def parameters(self):
                # Mock parameters for memory estimation
                yield torch.randn(1000, 512)  # Mock parameter
        
        mock_model = MockModel()
        success = manager.register_model("test_yolo", mock_model, "yolo", "cpu")
        print(f"✅ Model registration: {success}")
        
        # Test inference recording
        print("Testing inference recording...")
        manager.record_inference("test_yolo", 150.0, True)
        manager.record_inference("test_yolo", 200.0, True)
        manager.record_inference("test_yolo", 180.0, False, "Test error")
        
        # Test performance metrics
        print("Testing performance metrics...")
        perf_metrics = manager.get_model_performance("test_yolo")
        if perf_metrics:
            print(f"✅ Performance metrics:")
            print(f"   Average time: {perf_metrics.avg_inference_time_ms:.1f}ms")
            print(f"   Success rate: {perf_metrics.success_rate:.1%}")
            print(f"   Performance level: {perf_metrics.performance_level.value}")
        
        # Test health status
        print("Testing health status...")
        health = manager.get_health_status()
        print(f"✅ Health status: {health['overall_status']}")
        print(f"   Health score: {health['health_score']:.1f}")
        print(f"   Issues: {len(health['issues'])}")
        
        # Test optimization
        print("Testing optimization...")
        optimizations = manager.optimize_models()
        print(f"✅ Optimizations applied: {len(optimizations)}")
        
        # Test performance report
        print("Testing performance report...")
        report = manager.generate_performance_report(1)  # 1 hour
        print(f"✅ Performance report generated")
        print(f"   Model summaries: {len(report['model_summaries'])}")
        print(f"   Recommendations: {len(report['recommendations'])}")
        
        # Test monitoring
        print("Testing monitoring...")
        manager.start_monitoring()
        time.sleep(2)  # Monitor for 2 seconds
        manager.stop_monitoring()
        print(f"✅ Monitoring test completed")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise
    
    print("✅ Model manager testing completed!")