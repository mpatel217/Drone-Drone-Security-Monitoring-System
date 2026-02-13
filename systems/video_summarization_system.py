#!/usr/bin/env python3
"""
Video Summarization System for FLYTBASE Drone Security Platform.

This system integrates video processing, AI analysis, and real-time summarization
capabilities with follow-up question answering using the existing FLYTBASE architecture.
"""

import cv2
import numpy as np
import asyncio
import time
import json
import threading
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from pathlib import Path
from datetime import datetime, timedelta
from queue import Queue, Empty
from enum import Enum

# Core imports from existing FLYTBASE architecture
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config.settings import get_settings
from src.utils.logging_config import get_logger
from src.utils.helpers import get_timestamp
from src.ai.vlm_analyzer import VLMAnalyzer, AnalysisConfig, VLMModel, AnalysisType
from src.agents.video_summarization_agent import VideoSummarizationAgent, VideoSummarizationConfig, SummarizationType, VideoSummaryFormat
from src.video.video_processor import VideoProcessor
from systems.ai_analysis_module import GeminiAIAnalyzer


class VideoStreamType(Enum):
    """Types of video input streams."""
    FILE = "file"
    WEBCAM = "webcam" 
    IP_CAMERA = "ip_camera"
    DRONE_FEED = "drone_feed"
    RTSP = "rtsp"


class ProcessingMode(Enum):
    """Video processing modes."""
    REAL_TIME = "real_time"
    BATCH = "batch"
    STREAMING = "streaming"
    INTERACTIVE = "interactive"


@dataclass
class VideoSummarizationConfig:
    """Configuration for video summarization system."""
    # Video processing settings
    frame_sampling_rate: int = 30  # Process every N frames
    max_video_duration: float = 3600.0  # Max 1 hour
    enable_real_time: bool = True
    
    # Summary settings
    default_summary_type: SummarizationType = SummarizationType.BRIEF
    summary_interval_seconds: float = 30.0
    max_summary_length: int = 200
    enable_follow_up_qa: bool = True
    
    # AI settings
    use_gemini_api: bool = True
    use_vlm_analysis: bool = True
    gemini_api_key: Optional[str] = None
    vlm_model: str = "Qwen/Qwen2-VL-2B-Instruct"
    
    # Performance settings
    max_concurrent_videos: int = 5
    buffer_size: int = 100
    processing_timeout: float = 300.0  # 5 minutes
    
    # Output settings
    save_summaries: bool = True
    output_directory: str = "data/video_summaries"
    enable_visualization: bool = False


@dataclass
class VideoProcessingSession:
    """Active video processing session."""
    session_id: str
    video_source: str
    stream_type: VideoStreamType
    processing_mode: ProcessingMode
    config: VideoSummarizationConfig
    start_time: datetime
    frames_processed: int = 0
    summaries_generated: int = 0
    questions_answered: int = 0
    is_active: bool = True
    error_message: Optional[str] = None


class VideoSummarizationSystem:
    """
    Comprehensive video summarization system integrating all FLYTBASE components.
    
    This system provides:
    1. Real-time video processing and summarization
    2. Multi-modal AI analysis using VLM and Gemini
    3. Interactive follow-up question answering
    4. Integration with existing security infrastructure
    5. Scalable processing for multiple video streams
    """
    
    def __init__(self, config: VideoSummarizationConfig = None):
        """
        Initialize video summarization system.
        
        Args:
            config: System configuration
        """
        self.config = config or VideoSummarizationConfig()
        self.settings = get_settings()
        self.logger = get_logger("video_summarization_system")
        
        # Core components
        self.vlm_analyzer = None
        self.video_summarization_agent = None
        self.gemini_analyzer = None
        self.video_processor = None
        
        # Processing state
        self.active_sessions: Dict[str, VideoProcessingSession] = {}
        self.processing_queue = Queue(maxsize=self.config.max_concurrent_videos)
        self.results_cache: Dict[str, Dict[str, Any]] = {}
        
        # Performance tracking
        self.total_videos_processed = 0
        self.total_summaries_generated = 0
        self.total_questions_answered = 0
        self.processing_times = []
        
        # Threading
        self.processing_threads: List[threading.Thread] = []
        self.shutdown_event = threading.Event()
        
        self.logger.info("Video Summarization System initialized", extra={
            "real_time_enabled": config.enable_real_time if config else True,
            "max_concurrent": config.max_concurrent_videos if config else 5
        })
    
    async def initialize(self) -> bool:
        """Initialize all system components."""
        try:
            self.logger.info("Initializing video summarization system components...")
            
            # Initialize VLM analyzer
            vlm_config = AnalysisConfig(
                model_name=VLMModel.QWEN2_VL_2B,
                device="auto",
                max_tokens=512,
                temperature=0.3
            )
            self.vlm_analyzer = VLMAnalyzer(vlm_config)
            
            # Initialize video summarization agent
            agent_config = VideoSummarizationConfig(
                name="VideoSummarizationAgent",
                description="Real-time video summarization with QA",
                enable_real_time=self.config.enable_real_time,
                gemini_api_key=self.config.gemini_api_key
            )
            self.video_summarization_agent = VideoSummarizationAgent(agent_config)
            await self.video_summarization_agent.initialize()
            
            # Initialize Gemini analyzer
            if self.config.use_gemini_api:
                self.gemini_analyzer = GeminiAIAnalyzer(self.config.gemini_api_key)
            
            # Initialize video processor
            self.video_processor = VideoProcessor()
            
            # Create output directory
            os.makedirs(self.config.output_directory, exist_ok=True)
            
            # Start processing threads
            self._start_processing_threads()
            
            self.logger.info("Video summarization system initialized successfully", extra={
                "vlm_available": self.vlm_analyzer is not None,
                "agent_ready": self.video_summarization_agent is not None,
                "gemini_enabled": self.gemini_analyzer is not None and self.gemini_analyzer.enabled,
                "processing_threads": len(self.processing_threads)
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize video summarization system: {e}")
            return False
    
    async def process_video(
        self,
        video_source: str,
        stream_type: VideoStreamType = VideoStreamType.FILE,
        processing_mode: ProcessingMode = ProcessingMode.BATCH,
        summary_type: SummarizationType = None,
        custom_config: VideoSummarizationConfig = None
    ) -> Dict[str, Any]:
        """
        Process a video and generate summarization.
        
        Args:
            video_source: Path to video file or stream URL
            stream_type: Type of video input
            processing_mode: How to process the video
            summary_type: Type of summary to generate
            custom_config: Custom configuration for this video
            
        Returns:
            Processing results with summary and metadata
        """
        session_id = f"session_{int(time.time())}_{len(self.active_sessions)}"
        start_time = time.time()
        
        self.logger.info(f"Starting video processing", extra={
            "session_id": session_id,
            "video_source": video_source,
            "stream_type": stream_type.value,
            "processing_mode": processing_mode.value
        })
        
        try:
            # Create processing session
            session = VideoProcessingSession(
                session_id=session_id,
                video_source=video_source,
                stream_type=stream_type,
                processing_mode=processing_mode,
                config=custom_config or self.config,
                start_time=datetime.now()
            )
            
            self.active_sessions[session_id] = session
            
            # Process based on mode
            if processing_mode == ProcessingMode.REAL_TIME:
                result = await self._process_video_realtime(session)
            elif processing_mode == ProcessingMode.STREAMING:
                result = await self._process_video_streaming(session)
            elif processing_mode == ProcessingMode.INTERACTIVE:
                result = await self._process_video_interactive(session)
            else:  # BATCH mode
                result = await self._process_video_batch(session)
            
            # Update session
            session.is_active = False
            processing_time = (time.time() - start_time) * 1000
            self.processing_times.append(processing_time)
            
            # Generate final summary
            final_result = await self._generate_final_summary(session, result, processing_time)
            
            # Cache result
            self.results_cache[session_id] = final_result
            
            # Update global metrics
            self.total_videos_processed += 1
            self.total_summaries_generated += result.get("summaries_count", 0)
            
            self.logger.info(f"Video processing completed", extra={
                "session_id": session_id,
                "processing_time_ms": processing_time,
                "frames_processed": session.frames_processed,
                "summaries_generated": session.summaries_generated
            })
            
            return final_result
            
        except Exception as e:
            error_msg = f"Video processing failed: {e}"
            self.logger.error(error_msg, extra={"session_id": session_id})
            
            if session_id in self.active_sessions:
                self.active_sessions[session_id].error_message = str(e)
                self.active_sessions[session_id].is_active = False
            
            return {
                "session_id": session_id,
                "status": "error",
                "error": str(e),
                "processing_time_ms": (time.time() - start_time) * 1000,
                "timestamp": get_timestamp()
            }
    
    async def ask_video_question(
        self,
        session_id: str,
        question: str,
        question_type: str = "general"
    ) -> Dict[str, Any]:
        """
        Ask a follow-up question about processed video.
        
        Args:
            session_id: ID of video processing session
            question: Question about video content
            question_type: Type of question
            
        Returns:
            Answer to the question
        """
        start_time = time.time()
        
        self.logger.info(f"Processing video question", extra={
            "session_id": session_id,
            "question": question[:50],
            "question_type": question_type
        })
        
        try:
            # Check if session exists and has cached results
            if session_id not in self.results_cache:
                return {
                    "error": f"Video session not found: {session_id}",
                    "timestamp": get_timestamp()
                }
            
            cached_result = self.results_cache[session_id]
            
            # Use video summarization agent for QA
            if self.video_summarization_agent:
                # Get video summary from cached results
                video_summary = cached_result.get("video_summary", {})
                
                # Create a mock video ID for the agent
                video_id = cached_result.get("video_id", session_id)
                
                # If agent has the video summary, ask the question
                if video_id in self.video_summarization_agent.video_summaries:
                    qa_response = await self.video_summarization_agent.ask_video_question(
                        video_id, question, question_type
                    )
                    
                    self.total_questions_answered += 1
                    
                    return {
                        "session_id": session_id,
                        "question": question,
                        "answer": qa_response.answer,
                        "confidence": qa_response.confidence,
                        "supporting_evidence": qa_response.supporting_evidence,
                        "relevant_timestamps": qa_response.relevant_timestamps,
                        "processing_time_ms": qa_response.processing_time_ms,
                        "timestamp": qa_response.timestamp
                    }
            
            # Fallback: Answer based on cached video analysis
            answer = self._generate_fallback_answer(question, cached_result)
            
            return {
                "session_id": session_id,
                "question": question,
                "answer": answer,
                "confidence": 0.6,
                "supporting_evidence": [],
                "relevant_timestamps": [],
                "processing_time_ms": (time.time() - start_time) * 1000,
                "timestamp": get_timestamp()
            }
            
        except Exception as e:
            error_msg = f"Video question processing failed: {e}"
            self.logger.error(error_msg)
            
            return {
                "session_id": session_id,
                "question": question,
                "error": str(e),
                "processing_time_ms": (time.time() - start_time) * 1000,
                "timestamp": get_timestamp()
            }
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status and performance metrics."""
        
        # Calculate performance metrics
        avg_processing_time = sum(self.processing_times) / len(self.processing_times) if self.processing_times else 0
        
        # Active session status
        active_count = sum(1 for session in self.active_sessions.values() if session.is_active)
        error_count = sum(1 for session in self.active_sessions.values() if session.error_message)
        
        return {
            "system_status": "active" if not self.shutdown_event.is_set() else "shutting_down",
            "active_sessions": active_count,
            "total_sessions": len(self.active_sessions),
            "error_sessions": error_count,
            "cached_results": len(self.results_cache),
            "performance_metrics": {
                "total_videos_processed": self.total_videos_processed,
                "total_summaries_generated": self.total_summaries_generated,
                "total_questions_answered": self.total_questions_answered,
                "average_processing_time_ms": avg_processing_time,
                "processing_threads": len([t for t in self.processing_threads if t.is_alive()])
            },
            "component_status": {
                "vlm_analyzer": self.vlm_analyzer is not None,
                "video_agent": self.video_summarization_agent is not None,
                "gemini_analyzer": self.gemini_analyzer is not None and getattr(self.gemini_analyzer, 'enabled', False),
                "video_processor": self.video_processor is not None
            },
            "configuration": {
                "real_time_enabled": self.config.enable_real_time,
                "max_concurrent": self.config.max_concurrent_videos,
                "follow_up_qa": self.config.enable_follow_up_qa,
                "summary_interval": self.config.summary_interval_seconds
            },
            "timestamp": get_timestamp()
        }
    
    async def shutdown(self) -> None:
        """Shutdown the video summarization system."""
        self.logger.info("Shutting down video summarization system...")
        
        # Set shutdown event
        self.shutdown_event.set()
        
        # Mark all active sessions as inactive
        for session in self.active_sessions.values():
            session.is_active = False
        
        # Wait for processing threads to finish
        for thread in self.processing_threads:
            if thread.is_alive():
                thread.join(timeout=5.0)
        
        self.logger.info("Video summarization system shutdown completed")
    
    async def _process_video_batch(self, session: VideoProcessingSession) -> Dict[str, Any]:
        """Process video in batch mode."""
        
        # Use the video summarization agent for batch processing
        summary = await self.video_summarization_agent.summarize_video(
            session.video_source,
            session.config.default_summary_type,
            VideoSummaryFormat.TEXT,
            real_time=False
        )
        
        # Update session metrics
        session.frames_processed = summary.frames_analyzed
        session.summaries_generated = 1
        
        return {
            "video_summary": summary.to_dict(),
            "processing_mode": "batch",
            "summaries_count": 1
        }
    
    async def _process_video_realtime(self, session: VideoProcessingSession) -> Dict[str, Any]:
        """Process video in real-time mode."""
        
        # Use the video summarization agent for real-time processing
        summary = await self.video_summarization_agent.summarize_video(
            session.video_source,
            session.config.default_summary_type,
            VideoSummaryFormat.TEXT,
            real_time=True
        )
        
        # Update session metrics
        session.frames_processed = summary.frames_analyzed
        session.summaries_generated = 1
        
        return {
            "video_summary": summary.to_dict(),
            "processing_mode": "real_time",
            "summaries_count": 1
        }
    
    async def _process_video_streaming(self, session: VideoProcessingSession) -> Dict[str, Any]:
        """Process video in streaming mode."""
        
        # For streaming, we would process chunks over time
        # For now, use batch processing as base
        result = await self._process_video_batch(session)
        result["processing_mode"] = "streaming"
        
        return result
    
    async def _process_video_interactive(self, session: VideoProcessingSession) -> Dict[str, Any]:
        """Process video in interactive mode optimized for Q&A."""
        
        # Process with detailed analysis for better Q&A
        summary = await self.video_summarization_agent.summarize_video(
            session.video_source,
            SummarizationType.INTERACTIVE,
            VideoSummaryFormat.TEXT,
            real_time=False
        )
        
        # Update session metrics
        session.frames_processed = summary.frames_analyzed
        session.summaries_generated = 1
        
        return {
            "video_summary": summary.to_dict(),
            "processing_mode": "interactive",
            "summaries_count": 1,
            "qa_optimized": True
        }
    
    async def _generate_final_summary(
        self,
        session: VideoProcessingSession,
        processing_result: Dict[str, Any],
        processing_time: float
    ) -> Dict[str, Any]:
        """Generate final comprehensive summary of processing results."""
        
        video_summary = processing_result.get("video_summary", {})
        
        return {
            "session_id": session.session_id,
            "video_source": session.video_source,
            "stream_type": session.stream_type.value,
            "processing_mode": session.processing_mode.value,
            "status": "completed",
            
            # Video summary
            "video_id": video_summary.get("video_id", session.session_id),
            "one_sentence_summary": video_summary.get("one_sentence_summary", "Video processed successfully"),
            "detailed_summary": video_summary.get("detailed_summary", ""),
            "key_objects": video_summary.get("key_objects", []),
            "key_activities": video_summary.get("key_activities", []),
            "security_events": video_summary.get("security_events", []),
            "timeline": video_summary.get("timeline", []),
            
            # Processing metrics
            "frames_processed": session.frames_processed,
            "summaries_generated": session.summaries_generated,
            "processing_time_ms": processing_time,
            "video_duration": video_summary.get("video_duration", 0.0),
            "confidence_score": video_summary.get("confidence_score", 0.0),
            
            # System information
            "ai_analysis": {
                "vlm_used": self.vlm_analyzer is not None,
                "gemini_used": self.gemini_analyzer is not None and getattr(self.gemini_analyzer, 'enabled', False),
                "analysis_type": video_summary.get("summary_type", "brief")
            },
            
            # Follow-up capability
            "follow_up_available": self.config.enable_follow_up_qa,
            "supported_questions": [
                "What objects were in the video?",
                "What activities occurred?",
                "Were there any security concerns?",
                "What happened at specific times?",
                "How many people/vehicles were detected?"
            ] if self.config.enable_follow_up_qa else [],
            
            "timestamp": get_timestamp()
        }
    
    def _generate_fallback_answer(self, question: str, cached_result: Dict[str, Any]) -> str:
        """Generate fallback answer when agent QA is not available."""
        
        question_lower = question.lower()
        
        if "object" in question_lower:
            objects = cached_result.get("key_objects", [])
            if objects:
                return f"The video contains the following objects: {', '.join(objects)}."
            else:
                return "No specific objects were identified in the video analysis."
        
        elif "activity" in question_lower or "happen" in question_lower:
            activities = cached_result.get("key_activities", [])
            if activities:
                return f"Key activities in the video include: {'. '.join(activities[:3])}."
            else:
                return "No specific activities were identified in the video."
        
        elif "security" in question_lower or "threat" in question_lower:
            security_events = cached_result.get("security_events", [])
            if security_events:
                return f"Security analysis detected {len(security_events)} events requiring attention."
            else:
                return "No security concerns were identified in the video."
        
        elif "people" in question_lower or "person" in question_lower:
            objects = cached_result.get("key_objects", [])
            person_count = sum(1 for obj in objects if "person" in obj.lower())
            return f"Approximately {person_count} people were detected in the video." if person_count > 0 else "No people were clearly identified in the video."
        
        elif "vehicle" in question_lower or "car" in question_lower:
            objects = cached_result.get("key_objects", [])
            vehicle_count = sum(1 for obj in objects if any(vehicle in obj.lower() for vehicle in ["vehicle", "car", "truck", "bus"]))
            return f"Approximately {vehicle_count} vehicles were detected in the video." if vehicle_count > 0 else "No vehicles were clearly identified in the video."
        
        else:
            # Generic response
            summary = cached_result.get("one_sentence_summary", "Video was processed successfully.")
            return f"Based on the video analysis: {summary}"
    
    def _start_processing_threads(self) -> None:
        """Start background processing threads."""
        
        # For now, we'll use async processing instead of separate threads
        # This could be expanded for true concurrent processing
        self.logger.info("Processing threads management initialized")


async def main():
    """Main demonstration of video summarization system."""
    
    print("🎬 FLYTBASE Video Summarization System")
    print("=" * 50)
    
    # Initialize system
    config = VideoSummarizationConfig(
        enable_real_time=True,
        enable_follow_up_qa=True,
        use_gemini_api=True,  # Will use mock if no API key
        use_vlm_analysis=True,
        max_concurrent_videos=3
    )
    
    system = VideoSummarizationSystem(config)
    
    try:
        # Initialize system
        print("🔧 Initializing system components...")
        success = await system.initialize()
        if not success:
            print("❌ System initialization failed")
            return
        
        print("✅ System initialized successfully")
        
        # Test video processing
        print("\n📹 Processing test video...")
        
        result = await system.process_video(
            "test_surveillance_video.mp4",
            VideoStreamType.FILE,
            ProcessingMode.BATCH,
            SummarizationType.BRIEF
        )
        
        if "error" not in result:
            print(f"✅ Video processed successfully:")
            print(f"   Session ID: {result['session_id']}")
            print(f"   One-sentence summary: {result['one_sentence_summary']}")
            print(f"   Key objects: {result['key_objects']}")
            print(f"   Processing time: {result['processing_time_ms']:.1f}ms")
            print(f"   Frames processed: {result['frames_processed']}")
            
            # Test follow-up questions
            if result['follow_up_available']:
                print(f"\n❓ Testing follow-up questions...")
                
                questions = [
                    "What objects were in the video?",
                    "How many people were detected?",
                    "Were there any security concerns?",
                    "What activities occurred in the video?"
                ]
                
                for question in questions:
                    qa_result = await system.ask_video_question(
                        result['session_id'],
                        question,
                        "general"
                    )
                    
                    if "error" not in qa_result:
                        print(f"   Q: {question}")
                        print(f"   A: {qa_result['answer'][:100]}...")
                        print(f"   Confidence: {qa_result['confidence']:.2f}")
                        print()
        else:
            print(f"❌ Video processing failed: {result['error']}")
        
        # System status
        status = system.get_system_status()
        print(f"📊 System Status:")
        print(f"   Videos processed: {status['performance_metrics']['total_videos_processed']}")
        print(f"   Questions answered: {status['performance_metrics']['total_questions_answered']}")
        print(f"   Active sessions: {status['active_sessions']}")
        print(f"   Components ready: VLM={status['component_status']['vlm_analyzer']}, Agent={status['component_status']['video_agent']}, Gemini={status['component_status']['gemini_analyzer']}")
        
    except Exception as e:
        print(f"❌ System error: {e}")
        
    finally:
        # Shutdown system
        await system.shutdown()
        print("✅ System shutdown completed")


if __name__ == "__main__":
    asyncio.run(main())