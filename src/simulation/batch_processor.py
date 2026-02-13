#!/usr/bin/env python3
"""
Batch simulation processor for Drone Security Agent.

This module coordinates multiple simulation components to generate
comprehensive test datasets and simulate complex scenarios.
"""

import json
import time
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Tuple, Optional, Any, Iterator, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
from datetime import datetime, timedelta
from enum import Enum
import sqlite3

from ..config.constants import VISDRONE_CLASSES, SECURITY_ZONES
from ..config.settings import get_settings
from ..utils.helpers import get_timestamp, format_duration
from ..utils.exceptions import SimulationError, ValidationError
from ..utils.logging_config import get_logger
from .telemetry_simulator import TelemetrySimulator, FlightPattern, TelemetryPoint
from .frame_simulator import FrameSimulator, SecurityScenario, FrameData
from .visdrone_data import VisdroneDataGenerator, VisdroneImage, VISDRONE_SCENARIOS
from .video_processor import MockVideoProcessor, ProcessingResult


class SimulationMode(Enum):
    """Simulation execution modes."""
    SEQUENTIAL = "sequential"      # Process one after another
    PARALLEL = "parallel"         # Process multiple components simultaneously
    STREAMING = "streaming"       # Real-time simulation
    BATCH = "batch"              # Large batch processing


class SimulationStatus(Enum):
    """Simulation status tracking."""
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class SimulationConfig:
    """Configuration for batch simulation."""
    name: str
    description: str
    duration_minutes: float
    num_frames: int
    telemetry_pattern: FlightPattern
    scenario_sequence: List[SecurityScenario]
    output_directory: Path
    mode: SimulationMode = SimulationMode.SEQUENTIAL
    save_intermediate: bool = True
    generate_reports: bool = True
    parallel_workers: int = 4
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        # Convert enums to strings
        data['telemetry_pattern'] = self.telemetry_pattern.value
        data['scenario_sequence'] = [s.value for s in self.scenario_sequence]
        data['mode'] = self.mode.value
        data['output_directory'] = str(self.output_directory)
        return data


@dataclass
class SimulationResults:
    """Results from batch simulation."""
    config: SimulationConfig
    start_time: str
    end_time: str
    duration_seconds: float
    status: SimulationStatus
    
    # Component results
    telemetry_points: List[TelemetryPoint]
    frame_data: List[FrameData]
    visdrone_images: List[VisdroneImage]
    processing_results: List[ProcessingResult]
    
    # Metrics
    frames_generated: int
    frames_processed: int
    total_detections: int
    error_count: int
    average_processing_time: float
    
    # File paths
    output_files: Dict[str, Path]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (excluding large data arrays)."""
        return {
            "config": self.config.to_dict(),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_seconds": self.duration_seconds,
            "status": self.status.value,
            "metrics": {
                "frames_generated": self.frames_generated,
                "frames_processed": self.frames_processed,
                "total_detections": self.total_detections,
                "error_count": self.error_count,
                "average_processing_time": self.average_processing_time
            },
            "output_files": {k: str(v) for k, v in self.output_files.items()}
        }
    
    def save_summary(self, filepath: Path) -> None:
        """Save results summary to JSON file."""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)


class BatchSimulator:
    """
    Coordinates multiple simulation components for comprehensive testing.
    """
    
    def __init__(self):
        """Initialize the batch simulator."""
        self.settings = get_settings()
        self.logger = get_logger("batch_simulator")
        
        # Initialize component simulators
        self.telemetry_simulator = TelemetrySimulator()
        self.frame_simulator = FrameSimulator()
        self.visdrone_generator = VisdroneDataGenerator()
        self.video_processor = MockVideoProcessor()
        
        # Simulation state
        self.current_simulation = None
        self.status = SimulationStatus.INITIALIZING
        self.progress_callbacks: List[Callable] = []
        
        self.logger.info("Batch simulator initialized")
    
    def add_progress_callback(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Add a callback function to receive progress updates."""
        self.progress_callbacks.append(callback)
    
    def run_simulation(self, config: SimulationConfig) -> SimulationResults:
        """
        Run a complete simulation based on configuration.
        
        Args:
            config: Simulation configuration
            
        Returns:
            Simulation results
        """
        self.current_simulation = config
        self.status = SimulationStatus.RUNNING
        start_time = datetime.now()
        
        self.logger.info(f"Starting simulation: {config.name}", extra={
            "duration_minutes": config.duration_minutes,
            "num_frames": config.num_frames,
            "mode": config.mode.value
        })
        
        try:
            # Create output directory
            config.output_directory.mkdir(parents=True, exist_ok=True)
            
            # Initialize results
            results = SimulationResults(
                config=config,
                start_time=get_timestamp(),
                end_time="",
                duration_seconds=0.0,
                status=SimulationStatus.RUNNING,
                telemetry_points=[],
                frame_data=[],
                visdrone_images=[],
                processing_results=[],
                frames_generated=0,
                frames_processed=0,
                total_detections=0,
                error_count=0,
                average_processing_time=0.0,
                output_files={}
            )
            
            # Run simulation based on mode
            if config.mode == SimulationMode.SEQUENTIAL:
                self._run_sequential_simulation(config, results)
            elif config.mode == SimulationMode.PARALLEL:
                self._run_parallel_simulation(config, results)
            elif config.mode == SimulationMode.STREAMING:
                self._run_streaming_simulation(config, results)
            else:  # BATCH
                self._run_batch_simulation(config, results)
            
            # Finalize results
            end_time = datetime.now()
            results.end_time = get_timestamp()
            results.duration_seconds = (end_time - start_time).total_seconds()
            results.status = SimulationStatus.COMPLETED
            
            # Generate reports if requested
            if config.generate_reports:
                self._generate_reports(results)
            
            self.logger.info(f"Simulation completed: {config.name}", extra={
                "duration_seconds": results.duration_seconds,
                "frames_generated": results.frames_generated,
                "total_detections": results.total_detections
            })
            
            return results
            
        except Exception as e:
            self.logger.error(f"Simulation failed: {e}")
            results.status = SimulationStatus.FAILED
            results.end_time = get_timestamp()
            results.duration_seconds = (datetime.now() - start_time).total_seconds()
            raise SimulationError(f"Simulation failed: {e}")
        
        finally:
            self.status = SimulationStatus.INITIALIZING
            self.current_simulation = None
    
    def _run_sequential_simulation(self, config: SimulationConfig, results: SimulationResults) -> None:
        """Run simulation components sequentially."""
        self.logger.info("Running sequential simulation")
        
        # Step 1: Generate telemetry data
        self._update_progress("Generating telemetry data...", 0.1)
        telemetry_points = self.telemetry_simulator.generate_flight_path(
            config.telemetry_pattern,
            config.duration_minutes
        )
        results.telemetry_points = telemetry_points
        
        # Step 2: Generate frame data aligned with telemetry
        self._update_progress("Generating frame data...", 0.3)
        frame_data = []
        scenario_cycle = 0
        
        for i in range(config.num_frames):
            # Select scenario from sequence
            scenario = config.scenario_sequence[scenario_cycle % len(config.scenario_sequence)]
            
            # Get corresponding telemetry point
            telemetry_idx = int((i / config.num_frames) * len(telemetry_points))
            telemetry_idx = min(telemetry_idx, len(telemetry_points) - 1)
            telemetry = telemetry_points[telemetry_idx]
            
            # Generate frame with telemetry context
            frame = self.frame_simulator.generate_frame(i + 1, scenario)
            frame.gps_coordinates = (telemetry.latitude, telemetry.longitude)
            frame.altitude = telemetry.altitude
            frame.timestamp = telemetry.timestamp
            
            frame_data.append(frame)
            scenario_cycle += 1
            
        results.frame_data = frame_data
        results.frames_generated = len(frame_data)
        
        # Step 3: Generate VisDrone data
        self._update_progress("Generating VisDrone dataset...", 0.5)
        visdrone_images = []
        for i, frame in enumerate(frame_data):
            scenario_name = self._map_scenario_to_visdrone(config.scenario_sequence[i % len(config.scenario_sequence)])
            visdrone_image = self.visdrone_generator.generate_image(
                scenario_name,
                frame.gps_coordinates,
                frame.timestamp
            )
            visdrone_images.append(visdrone_image)
            
        results.visdrone_images = visdrone_images
        
        # Step 4: Process frames
        self._update_progress("Processing frames...", 0.7)
        processing_results = []
        processing_times = []
        
        for frame in frame_data:
            proc_result = self.video_processor.process_frame(frame)
            processing_results.append(proc_result)
            processing_times.append(proc_result.processing_time_ms)
            
            if proc_result.error_message:
                results.error_count += 1
            else:
                results.total_detections += len(proc_result.detections)
        
        results.processing_results = processing_results
        results.frames_processed = len(processing_results)
        results.average_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
        
        # Step 5: Save intermediate results
        if config.save_intermediate:
            self._update_progress("Saving results...", 0.9)
            self._save_intermediate_results(config, results)
    
    def _run_parallel_simulation(self, config: SimulationConfig, results: SimulationResults) -> None:
        """Run simulation components in parallel."""
        self.logger.info("Running parallel simulation")
        
        # Generate telemetry first (needed for context)
        telemetry_points = self.telemetry_simulator.generate_flight_path(
            config.telemetry_pattern,
            config.duration_minutes
        )
        results.telemetry_points = telemetry_points
        
        # Parallel processing setup
        with ThreadPoolExecutor(max_workers=config.parallel_workers) as executor:
            # Submit frame generation tasks
            frame_futures = []
            scenario_cycle = 0
            
            for i in range(config.num_frames):
                scenario = config.scenario_sequence[scenario_cycle % len(config.scenario_sequence)]
                telemetry_idx = int((i / config.num_frames) * len(telemetry_points))
                telemetry_idx = min(telemetry_idx, len(telemetry_points) - 1)
                
                future = executor.submit(
                    self._generate_frame_with_context,
                    i + 1, scenario, telemetry_points[telemetry_idx]
                )
                frame_futures.append(future)
                scenario_cycle += 1
            
            # Collect results
            frame_data = []
            for future in as_completed(frame_futures):
                try:
                    frame = future.result()
                    frame_data.append(frame)
                    self._update_progress(
                        f"Generated {len(frame_data)}/{config.num_frames} frames",
                        0.3 + (len(frame_data) / config.num_frames) * 0.4
                    )
                except Exception as e:
                    self.logger.warning(f"Frame generation failed: {e}")
                    results.error_count += 1
            
            # Sort by frame ID to maintain order
            frame_data.sort(key=lambda x: x.frame_id)
            results.frame_data = frame_data
            results.frames_generated = len(frame_data)
            
            # Process frames in parallel
            processing_futures = []
            for frame in frame_data:
                future = executor.submit(self.video_processor.process_frame, frame)
                processing_futures.append(future)
            
            processing_results = []
            processing_times = []
            
            for future in as_completed(processing_futures):
                try:
                    proc_result = future.result()
                    processing_results.append(proc_result)
                    processing_times.append(proc_result.processing_time_ms)
                    
                    if proc_result.error_message:
                        results.error_count += 1
                    else:
                        results.total_detections += len(proc_result.detections)
                        
                    self._update_progress(
                        f"Processed {len(processing_results)}/{len(frame_data)} frames",
                        0.7 + (len(processing_results) / len(frame_data)) * 0.2
                    )
                except Exception as e:
                    self.logger.warning(f"Frame processing failed: {e}")
                    results.error_count += 1
            
            # Sort by frame ID
            processing_results.sort(key=lambda x: x.frame_id)
            results.processing_results = processing_results
            results.frames_processed = len(processing_results)
            results.average_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
        
        # Save results
        if config.save_intermediate:
            self._save_intermediate_results(config, results)
    
    def _run_streaming_simulation(self, config: SimulationConfig, results: SimulationResults) -> None:
        """Run simulation in streaming mode."""
        self.logger.info("Running streaming simulation")
        
        # Generate telemetry path
        telemetry_points = self.telemetry_simulator.generate_flight_path(
            config.telemetry_pattern,
            config.duration_minutes
        )
        results.telemetry_points = telemetry_points
        
        # Simulate real-time processing
        frame_interval = (config.duration_minutes * 60) / config.num_frames
        processing_results = []
        frame_data = []
        scenario_cycle = 0
        
        for i in range(config.num_frames):
            # Simulate real-time delay
            time.sleep(min(frame_interval, 0.1))  # Cap at 100ms for testing
            
            scenario = config.scenario_sequence[scenario_cycle % len(config.scenario_sequence)]
            telemetry_idx = int((i / config.num_frames) * len(telemetry_points))
            telemetry_idx = min(telemetry_idx, len(telemetry_points) - 1)
            
            # Generate and process frame
            frame = self._generate_frame_with_context(i + 1, scenario, telemetry_points[telemetry_idx])
            proc_result = self.video_processor.process_frame(frame)
            
            frame_data.append(frame)
            processing_results.append(proc_result)
            
            if proc_result.error_message:
                results.error_count += 1
            else:
                results.total_detections += len(proc_result.detections)
            
            scenario_cycle += 1
            
            self._update_progress(
                f"Streaming frame {i+1}/{config.num_frames}",
                (i + 1) / config.num_frames
            )
        
        results.frame_data = frame_data
        results.processing_results = processing_results
        results.frames_generated = len(frame_data)
        results.frames_processed = len(processing_results)
        
        processing_times = [r.processing_time_ms for r in processing_results]
        results.average_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
    
    def _run_batch_simulation(self, config: SimulationConfig, results: SimulationResults) -> None:
        """Run large batch simulation."""
        self.logger.info("Running batch simulation")
        # For large batches, use sequential with periodic saves
        self._run_sequential_simulation(config, results)
    
    def _generate_frame_with_context(
        self, 
        frame_id: int, 
        scenario: SecurityScenario, 
        telemetry: TelemetryPoint
    ) -> FrameData:
        """Generate frame with telemetry context."""
        frame = self.frame_simulator.generate_frame(frame_id, scenario)
        frame.gps_coordinates = (telemetry.latitude, telemetry.longitude)
        frame.altitude = telemetry.altitude
        frame.timestamp = telemetry.timestamp
        return frame
    
    def _map_scenario_to_visdrone(self, scenario: SecurityScenario) -> str:
        """Map security scenario to VisDrone scenario name."""
        mapping = {
            SecurityScenario.NORMAL_ACTIVITY: "urban_traffic",
            SecurityScenario.SUSPICIOUS_PERSON: "residential",
            SecurityScenario.UNAUTHORIZED_VEHICLE: "parking_lot",
            SecurityScenario.PERIMETER_BREACH: "industrial",
            SecurityScenario.CROWD_GATHERING: "market_area",
            SecurityScenario.VEHICLE_SPEEDING: "highway",
            SecurityScenario.CONSTRUCTION_ACTIVITY: "construction",
            SecurityScenario.EMERGENCY_SITUATION: "school_zone"
        }
        return mapping.get(scenario, "urban_traffic")
    
    def _save_intermediate_results(self, config: SimulationConfig, results: SimulationResults) -> None:
        """Save intermediate simulation results."""
        output_files = {}
        
        # Save telemetry data
        telemetry_file = config.output_directory / "telemetry_data.json"
        with open(telemetry_file, 'w') as f:
            telemetry_data = [asdict(t) for t in results.telemetry_points]
            json.dump(telemetry_data, f, indent=2)
        output_files['telemetry'] = telemetry_file
        
        # Save frame data
        frames_file = config.output_directory / "frame_data.json"
        with open(frames_file, 'w') as f:
            frame_data = [frame.to_dict() for frame in results.frame_data]
            json.dump(frame_data, f, indent=2)
        output_files['frames'] = frames_file
        
        # Save processing results
        processing_file = config.output_directory / "processing_results.json"
        with open(processing_file, 'w') as f:
            processing_data = [result.to_dict() for result in results.processing_results]
            json.dump(processing_data, f, indent=2)
        output_files['processing'] = processing_file
        
        # Save VisDrone annotations if available
        if results.visdrone_images:
            visdrone_dir = config.output_directory / "visdrone_annotations"
            visdrone_dir.mkdir(exist_ok=True)
            for img in results.visdrone_images:
                self.visdrone_generator._save_annotations(img, visdrone_dir)
            output_files['visdrone'] = visdrone_dir
        
        results.output_files = output_files
        
        # Save summary
        summary_file = config.output_directory / "simulation_summary.json"
        results.save_summary(summary_file)
        output_files['summary'] = summary_file
    
    def _generate_reports(self, results: SimulationResults) -> None:
        """Generate analysis reports from simulation results."""
        self.logger.info("Generating simulation reports")
        
        report_dir = results.config.output_directory / "reports"
        report_dir.mkdir(exist_ok=True)
        
        # Detection statistics report
        detection_stats = self._analyze_detections(results.processing_results)
        stats_file = report_dir / "detection_statistics.json"
        with open(stats_file, 'w') as f:
            json.dump(detection_stats, f, indent=2)
        
        # Performance report
        performance_stats = self._analyze_performance(results)
        perf_file = report_dir / "performance_report.json"
        with open(perf_file, 'w') as f:
            json.dump(performance_stats, f, indent=2)
        
        # Scenario analysis
        scenario_stats = self._analyze_scenarios(results.frame_data, results.processing_results)
        scenario_file = report_dir / "scenario_analysis.json"
        with open(scenario_file, 'w') as f:
            json.dump(scenario_stats, f, indent=2)
        
        results.output_files.update({
            'detection_stats': stats_file,
            'performance_report': perf_file,
            'scenario_analysis': scenario_file
        })
    
    def _analyze_detections(self, processing_results: List[ProcessingResult]) -> Dict[str, Any]:
        """Analyze detection statistics."""
        stats = {
            "total_frames": len(processing_results),
            "total_detections": 0,
            "class_distribution": {},
            "confidence_distribution": {"high": 0, "medium": 0, "low": 0},
            "quality_distribution": {},
            "error_rate": 0.0
        }
        
        error_count = 0
        for result in processing_results:
            if result.error_message:
                error_count += 1
                continue
                
            stats["total_detections"] += len(result.detections)
            
            for detection in result.detections:
                # Class distribution
                class_name = detection.get("class_name", "unknown")
                stats["class_distribution"][class_name] = stats["class_distribution"].get(class_name, 0) + 1
                
                # Confidence distribution
                confidence = detection.get("confidence", 0)
                if confidence > 0.8:
                    stats["confidence_distribution"]["high"] += 1
                elif confidence > 0.6:
                    stats["confidence_distribution"]["medium"] += 1
                else:
                    stats["confidence_distribution"]["low"] += 1
                
                # Quality distribution
                quality = detection.get("quality", "unknown")
                stats["quality_distribution"][quality] = stats["quality_distribution"].get(quality, 0) + 1
        
        stats["error_rate"] = error_count / len(processing_results) if processing_results else 0
        return stats
    
    def _analyze_performance(self, results: SimulationResults) -> Dict[str, Any]:
        """Analyze processing performance."""
        return {
            "simulation_duration": results.duration_seconds,
            "frames_generated": results.frames_generated,
            "frames_processed": results.frames_processed,
            "average_processing_time_ms": results.average_processing_time,
            "processing_rate_fps": results.frames_processed / results.duration_seconds if results.duration_seconds > 0 else 0,
            "error_count": results.error_count,
            "error_rate": results.error_count / results.frames_generated if results.frames_generated > 0 else 0,
            "total_detections": results.total_detections,
            "detections_per_frame": results.total_detections / results.frames_processed if results.frames_processed > 0 else 0
        }
    
    def _analyze_scenarios(self, frame_data: List[FrameData], processing_results: List[ProcessingResult]) -> Dict[str, Any]:
        """Analyze scenario-specific performance."""
        scenario_stats = {}
        
        for frame, result in zip(frame_data, processing_results):
            scenario = getattr(frame, 'scenario', 'unknown')
            if scenario not in scenario_stats:
                scenario_stats[scenario] = {
                    "frame_count": 0,
                    "total_detections": 0,
                    "total_processing_time": 0.0,
                    "error_count": 0
                }
            
            stats = scenario_stats[scenario]
            stats["frame_count"] += 1
            stats["total_processing_time"] += result.processing_time_ms
            
            if result.error_message:
                stats["error_count"] += 1
            else:
                stats["total_detections"] += len(result.detections)
        
        # Calculate averages
        for scenario, stats in scenario_stats.items():
            stats["avg_detections_per_frame"] = stats["total_detections"] / stats["frame_count"]
            stats["avg_processing_time_ms"] = stats["total_processing_time"] / stats["frame_count"]
            stats["error_rate"] = stats["error_count"] / stats["frame_count"]
        
        return scenario_stats
    
    def _update_progress(self, message: str, progress: float) -> None:
        """Update progress and notify callbacks."""
        progress_data = {
            "message": message,
            "progress": progress,
            "timestamp": get_timestamp()
        }
        
        for callback in self.progress_callbacks:
            try:
                callback(progress_data)
            except Exception as e:
                self.logger.warning(f"Progress callback failed: {e}")


class SimulationRunner:
    """High-level simulation runner with predefined configurations."""
    
    def __init__(self):
        """Initialize simulation runner."""
        self.batch_simulator = BatchSimulator()
        self.logger = get_logger("simulation_runner")
        
    def run_basic_test(self, output_dir: str = "data/simulations/basic_test") -> SimulationResults:
        """Run basic functionality test simulation."""
        config = SimulationConfig(
            name="Basic Functionality Test",
            description="Basic test of all simulation components",
            duration_minutes=10.0,
            num_frames=50,
            telemetry_pattern=FlightPattern.CIRCULAR,
            scenario_sequence=[
                SecurityScenario.NORMAL_ACTIVITY,
                SecurityScenario.SUSPICIOUS_PERSON,
                SecurityScenario.NORMAL_ACTIVITY
            ],
            output_directory=Path(output_dir),
            mode=SimulationMode.SEQUENTIAL
        )
        
        return self.batch_simulator.run_simulation(config)
    
    def run_performance_test(self, output_dir: str = "data/simulations/performance_test") -> SimulationResults:
        """Run performance test simulation."""
        config = SimulationConfig(
            name="Performance Test",
            description="High-load performance testing",
            duration_minutes=30.0,
            num_frames=200,
            telemetry_pattern=FlightPattern.GRID,
            scenario_sequence=[
                SecurityScenario.NORMAL_ACTIVITY,
                SecurityScenario.CROWD_GATHERING,
                SecurityScenario.VEHICLE_SPEEDING,
                SecurityScenario.CONSTRUCTION_ACTIVITY
            ],
            output_directory=Path(output_dir),
            mode=SimulationMode.PARALLEL,
            parallel_workers=6
        )
        
        return self.batch_simulator.run_simulation(config)
    
    def run_security_scenarios(self, output_dir: str = "data/simulations/security_test") -> SimulationResults:
        """Run comprehensive security scenario test."""
        config = SimulationConfig(
            name="Security Scenarios Test",
            description="Test all security scenarios",
            duration_minutes=45.0,
            num_frames=300,
            telemetry_pattern=FlightPattern.PERIMETER,
            scenario_sequence=list(SecurityScenario),
            output_directory=Path(output_dir),
            mode=SimulationMode.SEQUENTIAL,
            generate_reports=True
        )
        
        return self.batch_simulator.run_simulation(config)


if __name__ == "__main__":
    # Test batch simulation
    print("🚀 Testing Batch Simulation System...")
    
    runner = SimulationRunner()
    
    # Add progress tracking
    def progress_callback(data):
        print(f"Progress: {data['progress']:.1%} - {data['message']}")
    
    runner.batch_simulator.add_progress_callback(progress_callback)
    
    try:
        # Run basic test
        print("\n🧪 Running basic functionality test...")
        results = runner.run_basic_test("test_output/basic_test")
        
        print(f"✅ Basic test completed:")
        print(f"   Duration: {results.duration_seconds:.1f}s")
        print(f"   Frames: {results.frames_generated}")
        print(f"   Detections: {results.total_detections}")
        print(f"   Errors: {results.error_count}")
        print(f"   Avg processing time: {results.average_processing_time:.1f}ms")
        
    except Exception as e:
        print(f"❌ Simulation failed: {e}")
        raise
    
    print("\n✅ Batch simulation system testing completed!")