#!/usr/bin/env python3
"""
High-Accuracy Security Detection System for FLYTBASE Drone Security Agent

This module implements a highly optimized, real-time object detection system
specifically designed for drone security surveillance with maximum accuracy.
"""

import cv2
import torch
import numpy as np
from ultralytics import YOLO
from transformers import CLIPProcessor, CLIPModel
import time
import json
import os
from datetime import datetime
from typing import List, Dict, Tuple, Optional
import warnings
warnings.filterwarnings('ignore')


class HighAccuracySecurityDetector:
    """Ultra-high accuracy security detection optimized for drone surveillance."""

    def __init__(self):
        """Initialize the high-accuracy detector."""
        # SECURITY-CRITICAL CLASSES ONLY (COCO dataset)
        self.CRITICAL_SECURITY_CLASSES = {
            0: 'person',          # HIGHEST PRIORITY - Human detection
            1: 'bicycle',         # Vehicle threats
            2: 'car',             # Vehicle threats  
            3: 'motorcycle',      # Vehicle threats
            5: 'bus',             # Large vehicle threats
            7: 'truck',           # Large vehicle threats
            14: 'bird',           # Potential drone misclassification
        }
        
        # ADVANCED DETECTION PARAMETERS
        self.HIGH_CONFIDENCE_THRESHOLD = 0.75   # Very high confidence required
        self.PERSON_CONFIDENCE_THRESHOLD = 0.65 # Slightly lower for person (most important)
        self.VEHICLE_CONFIDENCE_THRESHOLD = 0.80 # High confidence for vehicles
        self.NMS_THRESHOLD = 0.3                # Aggressive non-maximum suppression
        self.MIN_OBJECT_AREA = 400              # Minimum object area (20x20 pixels)
        self.MAX_DETECTIONS_PER_FRAME = 20      # Limit for performance
        
        # FRAME PROCESSING OPTIMIZATION
        self.TARGET_FPS = 15                    # Real-time target
        self.FRAME_SKIP_RATIO = 2               # Process every 2nd frame for speed
        self.IMAGE_RESIZE_FACTOR = 1.0          # No resize for max accuracy
        
        # Load optimized models
        self.yolo_model = None
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        
        # Performance tracking
        self.detection_stats = {
            'total_frames': 0,
            'total_detections': 0,
            'false_positive_reductions': 0,
            'processing_times': []
        }
        
        self._initialize_models()

    def _initialize_models(self):
        """Initialize models with maximum optimization."""
        print("Initializing HIGH-ACCURACY Security Detection System...")
        print(f"Device: {self.device.upper()}")
        
        # Load YOLOv10 with optimization
        self.yolo_model = YOLO('data/models/yolo/yolov10n.pt')
        
        # Optimize model for inference
        if self.device == 'cuda':
            self.yolo_model.to('cuda')
        
        print(f"✓ YOLOv10n loaded and optimized for {self.device}")
        print(f"✓ Security classes: {len(self.CRITICAL_SECURITY_CLASSES)}")
        print(f"✓ High confidence threshold: {self.HIGH_CONFIDENCE_THRESHOLD}")

    def _preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """Advanced frame preprocessing for better detection."""
        # Resize if needed (currently 1.0 = no resize for max accuracy)
        if self.IMAGE_RESIZE_FACTOR != 1.0:
            height, width = frame.shape[:2]
            new_width = int(width * self.IMAGE_RESIZE_FACTOR)
            new_height = int(height * self.IMAGE_RESIZE_FACTOR)
            frame = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        
        # Enhance contrast and brightness for better detection
        # Convert to LAB color space for better processing
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        
        # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        l = clahe.apply(l)
        
        # Merge back and convert to BGR
        enhanced_frame = cv2.merge([l, a, b])
        enhanced_frame = cv2.cvtColor(enhanced_frame, cv2.COLOR_LAB2BGR)
        
        return enhanced_frame

    def _is_security_relevant(self, class_id: int, confidence: float, bbox_area: float) -> bool:
        """Determine if detection is security-relevant with strict criteria."""
        
        # Must be in critical security classes
        if class_id not in self.CRITICAL_SECURITY_CLASSES:
            return False
        
        class_name = self.CRITICAL_SECURITY_CLASSES[class_id]
        
        # Apply class-specific confidence thresholds
        if class_name == 'person':
            min_confidence = self.PERSON_CONFIDENCE_THRESHOLD
            min_area = 300  # Smaller minimum for person detection
        elif class_name in ['car', 'truck', 'bus', 'motorcycle']:
            min_confidence = self.VEHICLE_CONFIDENCE_THRESHOLD
            min_area = 800  # Larger minimum for vehicles
        else:
            min_confidence = self.HIGH_CONFIDENCE_THRESHOLD
            min_area = self.MIN_OBJECT_AREA
        
        # Check confidence and area thresholds
        if confidence < min_confidence:
            return False
            
        if bbox_area < min_area:
            return False
        
        return True

    def _calculate_threat_level(self, detection: Dict) -> str:
        """Calculate security threat level based on multiple factors."""
        class_name = detection['class_name']
        confidence = detection['confidence']
        area = detection['area']
        center_x, center_y = detection['center']
        frame_center_x, frame_center_y = detection.get('frame_center', (640, 360))
        
        # Distance from frame center (normalized)
        center_distance = np.sqrt((center_x - frame_center_x)**2 + (center_y - frame_center_y)**2)
        max_distance = np.sqrt(frame_center_x**2 + frame_center_y**2)
        normalized_distance = center_distance / max_distance
        
        # Base threat scoring
        threat_score = 0
        
        # Class-based scoring
        if class_name == 'person':
            threat_score += 70  # Highest base score
            if confidence > 0.85:
                threat_score += 20
            if area > 2000:  # Large person detection
                threat_score += 10
        elif class_name in ['car', 'truck', 'bus']:
            threat_score += 40
            if confidence > 0.90:
                threat_score += 15
        elif class_name == 'motorcycle':
            threat_score += 50  # Higher than cars (more agile)
            if confidence > 0.85:
                threat_score += 15
        elif class_name == 'bird':
            threat_score += 20  # Could be drone
            if area > 500:  # Unusually large bird
                threat_score += 30
        else:
            threat_score += 30
        
        # Proximity bonus (closer to center = higher threat)
        if normalized_distance < 0.3:  # Very close to center
            threat_score += 15
        elif normalized_distance < 0.6:  # Moderately close
            threat_score += 5
        
        # Size factor
        if area > 5000:  # Very large object
            threat_score += 10
        
        # Convert to threat level
        if threat_score >= 80:
            return 'CRITICAL'
        elif threat_score >= 60:
            return 'HIGH'
        elif threat_score >= 40:
            return 'MEDIUM'
        else:
            return 'LOW'

    def detect_frame(self, frame: np.ndarray, frame_number: int = 0) -> Dict:
        """Perform high-accuracy detection on a single frame."""
        start_time = time.time()
        
        # Preprocess frame for better detection
        processed_frame = self._preprocess_frame(frame)
        
        # Get frame properties
        frame_height, frame_width = frame.shape[:2]
        frame_center = (frame_width // 2, frame_height // 2)
        
        # Run YOLO detection with optimized parameters
        results = self.yolo_model(
            processed_frame,
            conf=0.25,  # Lower initial threshold, we'll filter later
            iou=self.NMS_THRESHOLD,
            max_det=self.MAX_DETECTIONS_PER_FRAME,
            verbose=False,
            device=self.device
        )
        
        detections = results[0].boxes
        high_accuracy_detections = []
        
        if detections is not None and len(detections) > 0:
            for box in detections:
                conf = float(box.conf)
                cls_id = int(box.cls)
                bbox = box.xyxy[0].tolist()  # [x1, y1, x2, y2]
                
                # Calculate object properties
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                area = width * height
                center = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
                
                # Apply strict security filtering
                if self._is_security_relevant(cls_id, conf, area):
                    detection = {
                        'frame_number': frame_number,
                        'class_id': cls_id,
                        'class_name': self.CRITICAL_SECURITY_CLASSES[cls_id],
                        'confidence': conf,
                        'bbox': bbox,
                        'center': center,
                        'size': (width, height),
                        'area': area,
                        'frame_center': frame_center,
                        'aspect_ratio': width / height if height > 0 else 0
                    }
                    
                    # Calculate threat level
                    detection['threat_level'] = self._calculate_threat_level(detection)
                    
                    high_accuracy_detections.append(detection)
                else:
                    self.detection_stats['false_positive_reductions'] += 1
        
        processing_time = time.time() - start_time
        self.detection_stats['processing_times'].append(processing_time)
        self.detection_stats['total_frames'] += 1
        self.detection_stats['total_detections'] += len(high_accuracy_detections)
        
        return {
            'detections': high_accuracy_detections,
            'detection_count': len(high_accuracy_detections),
            'processing_time': processing_time,
            'fps': 1.0 / processing_time if processing_time > 0 else 0,
            'frame_info': {
                'number': frame_number,
                'size': (frame_width, frame_height),
                'total_objects_detected': len(detections) if detections is not None else 0,
                'security_relevant': len(high_accuracy_detections),
                'false_positives_filtered': (len(detections) if detections is not None else 0) - len(high_accuracy_detections)
            }
        }

    def process_video_high_accuracy(self, video_path: str, max_frames: Optional[int] = None) -> Dict:
        """Process video with maximum accuracy and real-time performance."""
        print(f"\n=== HIGH-ACCURACY SECURITY ANALYSIS ===")
        print(f"Video: {os.path.basename(video_path)}")
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': f'Could not open video file: {video_path}'}
        
        # Get video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps if fps > 0 else 0
        
        print(f"Properties: {width}x{height}, {duration:.1f}s, {fps}fps, {frame_count} frames")
        
        # Optimize processing parameters
        if max_frames is None:
            max_frames = min(frame_count, fps * 60)  # Process max 60 seconds
        
        # Calculate frame sampling for real-time performance
        frame_step = max(1, fps // self.TARGET_FPS)  # Sample frames for target FPS
        frames_to_process = min(max_frames // frame_step, frame_count // frame_step)
        
        print(f"Processing every {frame_step} frame(s) for {self.TARGET_FPS}fps target")
        print(f"Will process {frames_to_process} frames total")
        print()
        
        # Results structure
        analysis_results = {
            'video_info': {
                'path': video_path,
                'filename': os.path.basename(video_path),
                'resolution': f'{width}x{height}',
                'duration': duration,
                'original_fps': fps,
                'total_frames': frame_count,
                'frames_processed': 0
            },
            'processing_params': {
                'target_fps': self.TARGET_FPS,
                'frame_step': frame_step,
                'confidence_threshold': self.HIGH_CONFIDENCE_THRESHOLD,
                'person_threshold': self.PERSON_CONFIDENCE_THRESHOLD,
                'vehicle_threshold': self.VEHICLE_CONFIDENCE_THRESHOLD
            },
            'detections': [],
            'security_events': {
                'critical_threats': 0,
                'high_threats': 0,
                'medium_threats': 0,
                'low_threats': 0,
                'total_security_events': 0
            },
            'object_summary': {},
            'performance_metrics': {
                'avg_fps': 0,
                'avg_processing_time': 0,
                'real_time_ratio': 0,
                'false_positives_filtered': 0
            }
        }
        
        processed_frames = 0
        total_processing_time = 0
        
        # Process video frames
        for frame_idx in range(0, min(max_frames, frame_count), frame_step):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            
            if not ret:
                break
            
            timestamp = frame_idx / fps
            
            # Detect objects in frame
            frame_results = self.detect_frame(frame, frame_idx)
            total_processing_time += frame_results['processing_time']
            processed_frames += 1
            
            # Real-time progress display
            print(f"Frame {frame_idx:5d} (t={timestamp:6.1f}s) | ", end="")
            print(f"{frame_results['detection_count']:2d} threats | ", end="")
            print(f"{frame_results['fps']:4.1f} FPS | ", end="")
            
            if frame_results['detections']:
                threat_levels = [d['threat_level'] for d in frame_results['detections']]
                critical_count = threat_levels.count('CRITICAL')
                high_count = threat_levels.count('HIGH')
                medium_count = threat_levels.count('MEDIUM')
                low_count = threat_levels.count('LOW')
                
                threat_summary = []
                if critical_count > 0:
                    threat_summary.append(f"{critical_count}⚠️CRITICAL")
                if high_count > 0:
                    threat_summary.append(f"{high_count}🔴HIGH")
                if medium_count > 0:
                    threat_summary.append(f"{medium_count}🟡MED")
                if low_count > 0:
                    threat_summary.append(f"{low_count}🟢LOW")
                
                print(" ".join(threat_summary))
                
                # Show details for critical/high threats
                for detection in frame_results['detections']:
                    if detection['threat_level'] in ['CRITICAL', 'HIGH']:
                        print(f"    ⚡ {detection['class_name'].upper()}: {detection['confidence']:.2f} conf, {detection['threat_level']} threat")
            else:
                print("No threats detected")
            
            # Add detections with timestamp
            for detection in frame_results['detections']:
                detection['timestamp'] = timestamp
                analysis_results['detections'].append(detection)
                
                # Update security events
                threat_key = f"{detection['threat_level'].lower()}_threats"
                analysis_results['security_events'][threat_key] += 1
                analysis_results['security_events']['total_security_events'] += 1
                
                # Update object summary
                obj_name = detection['class_name']
                if obj_name not in analysis_results['object_summary']:
                    analysis_results['object_summary'][obj_name] = {
                        'count': 0,
                        'avg_confidence': 0,
                        'threat_levels': {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
                    }
                
                analysis_results['object_summary'][obj_name]['count'] += 1
                analysis_results['object_summary'][obj_name]['threat_levels'][detection['threat_level']] += 1
        
        cap.release()
        
        # Calculate final metrics
        if processed_frames > 0:
            avg_processing_time = total_processing_time / processed_frames
            avg_fps = 1.0 / avg_processing_time if avg_processing_time > 0 else 0
            real_time_ratio = avg_fps / fps if fps > 0 else 0
            
            # Update object summary with average confidence
            for obj_name in analysis_results['object_summary']:
                obj_detections = [d for d in analysis_results['detections'] if d['class_name'] == obj_name]
                if obj_detections:
                    avg_conf = sum(d['confidence'] for d in obj_detections) / len(obj_detections)
                    analysis_results['object_summary'][obj_name]['avg_confidence'] = avg_conf
            
            analysis_results['video_info']['frames_processed'] = processed_frames
            analysis_results['performance_metrics'] = {
                'avg_fps': avg_fps,
                'avg_processing_time': avg_processing_time,
                'total_processing_time': total_processing_time,
                'real_time_ratio': real_time_ratio,
                'frames_per_second_processed': processed_frames / (total_processing_time) if total_processing_time > 0 else 0,
                'false_positives_filtered': self.detection_stats['false_positive_reductions']
            }
        
        return analysis_results

    def generate_security_report(self, results: Dict) -> str:
        """Generate a comprehensive security analysis report."""
        if 'error' in results:
            return f"ERROR: {results['error']}"
        
        report = []
        report.append("=" * 60)
        report.append("FLYTBASE HIGH-ACCURACY SECURITY ANALYSIS REPORT")
        report.append("=" * 60)
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        # Video info
        video_info = results['video_info']
        report.append("VIDEO ANALYSIS:")
        report.append(f"  File: {video_info['filename']}")
        report.append(f"  Resolution: {video_info['resolution']}")
        report.append(f"  Duration: {video_info['duration']:.1f} seconds")
        report.append(f"  Frames processed: {video_info['frames_processed']}/{video_info['total_frames']}")
        report.append("")
        
        # Security summary
        security_events = results['security_events']
        report.append("SECURITY THREAT SUMMARY:")
        report.append(f"  🚨 CRITICAL threats: {security_events['critical_threats']}")
        report.append(f"  🔴 HIGH threats: {security_events['high_threats']}")
        report.append(f"  🟡 MEDIUM threats: {security_events['medium_threats']}")
        report.append(f"  🟢 LOW threats: {security_events['low_threats']}")
        report.append(f"  📊 Total security events: {security_events['total_security_events']}")
        report.append("")
        
        # Object detection summary
        if results['object_summary']:
            report.append("OBJECT DETECTION SUMMARY:")
            for obj_name, obj_data in results['object_summary'].items():
                threat_dist = obj_data['threat_levels']
                report.append(f"  {obj_name.upper()}:")
                report.append(f"    Count: {obj_data['count']}")
                report.append(f"    Avg Confidence: {obj_data['avg_confidence']:.2f}")
                report.append(f"    Threats: C:{threat_dist['CRITICAL']} H:{threat_dist['HIGH']} M:{threat_dist['MEDIUM']} L:{threat_dist['LOW']}")
        report.append("")
        
        # Performance metrics
        perf = results['performance_metrics']
        report.append("PERFORMANCE METRICS:")
        report.append(f"  Processing Speed: {perf['avg_fps']:.1f} FPS")
        report.append(f"  Real-time Ratio: {perf['real_time_ratio']:.2f}x")
        report.append(f"  Avg Processing Time: {perf['avg_processing_time']*1000:.1f}ms per frame")
        report.append(f"  False Positives Filtered: {perf['false_positives_filtered']}")
        report.append("")
        
        # Critical events detail
        critical_events = [d for d in results['detections'] if d['threat_level'] == 'CRITICAL']
        if critical_events:
            report.append("⚠️  CRITICAL SECURITY EVENTS:")
            for event in critical_events[:10]:  # Show first 10
                report.append(f"  t={event['timestamp']:.1f}s: {event['class_name'].upper()} "
                            f"(conf: {event['confidence']:.2f}, area: {event['area']:.0f}px²)")
        
        report.append("=" * 60)
        return "\n".join(report)


def main():
    """Test the high-accuracy security detector."""
    detector = HighAccuracySecurityDetector()
    
    # Find available videos
    videos_dir = 'videos'
    if not os.path.exists(videos_dir):
        print("No videos directory found!")
        return
    
    video_files = [f for f in os.listdir(videos_dir) 
                   if f.endswith(('.mp4', '.avi', '.mov', '.mkv'))]
    
    if not video_files:
        print("No video files found for testing!")
        return
    
    # Process the first video
    video_path = os.path.join(videos_dir, video_files[0])
    print(f"Testing with: {video_path}")
    
    # Run analysis
    results = detector.process_video_high_accuracy(video_path, max_frames=600)  # ~20 seconds
    
    if 'error' not in results:
        # Save detailed results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        results_file = f'high_accuracy_results_{timestamp}.json'
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        # Generate and display report
        report = detector.generate_security_report(results)
        print("\n" + report)
        print(f"\nDetailed results saved to: {results_file}")
    else:
        print(f"Error: {results['error']}")


if __name__ == "__main__":
    main()