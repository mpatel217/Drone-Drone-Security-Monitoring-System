#!/usr/bin/env python3
"""
Detailed Frame-by-Frame Analysis for Parking_Humans.mp4
Shows individual detections, bounding boxes, and threat classifications
"""

import cv2
import numpy as np
import time
import json
from datetime import datetime
from typing import List, Dict, Tuple, Optional

class DetailedFrameAnalyzer:
    """Detailed frame-by-frame analyzer with bounding box visualization"""
    
    def __init__(self):
        print("DETAILED FRAME ANALYZER INITIALIZED")
        print("Frame-by-frame detection with bounding box analysis")
        
        # Initialize background subtractor
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=50, detectShadows=True
        )
        
        # Colors for different threat levels
        self.threat_colors = {
            'CRITICAL': (0, 0, 255),    # Red
            'HIGH': (0, 165, 255),      # Orange
            'MEDIUM': (0, 255, 255),    # Yellow
            'LOW': (0, 255, 0)          # Green
        }
        
        # Threat level thresholds
        self.threat_thresholds = {
            'CRITICAL': 15000,  # Very large objects
            'HIGH': 8000,       # Large objects
            'MEDIUM': 3000,     # Medium objects
            'LOW': 500          # Small objects
        }
    
    def analyze_single_frame(self, frame: np.ndarray, frame_number: int, timestamp: float) -> Dict:
        """Detailed analysis of a single frame"""
        start_time = time.time()
        
        # Apply background subtraction
        fg_mask = self.bg_subtractor.apply(frame)
        
        # Clean up the mask
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Frame copy for visualization
        frame_viz = frame.copy()
        
        detections = []
        for i, contour in enumerate(contours):
            area = cv2.contourArea(contour)
            
            if area < 500:  # Filter noise
                continue
            
            # Get bounding rectangle
            x, y, w, h = cv2.boundingRect(contour)
            center = (x + w//2, y + h//2)
            
            # Calculate threat level
            threat_level = self._calculate_threat_level(area, center, frame.shape)
            
            # Get color for this threat level
            color = self.threat_colors[threat_level]
            
            # Draw bounding box on visualization
            cv2.rectangle(frame_viz, (x, y), (x + w, y + h), color, 2)
            
            # Add label
            label = f"{threat_level}({area:.0f}px2)"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
            cv2.rectangle(frame_viz, (x, y - label_size[1] - 10), 
                         (x + label_size[0], y), color, -1)
            cv2.putText(frame_viz, label, (x, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # Store detection data
            detection = {
                'detection_id': f"F{frame_number}_D{i}",
                'bbox': {
                    'x': x, 'y': y, 'width': w, 'height': h,
                    'x2': x + w, 'y2': y + h
                },
                'center': {'x': center[0], 'y': center[1]},
                'area': area,
                'threat_level': threat_level,
                'confidence': self._calculate_confidence(area, w, h),
                'aspect_ratio': w / h if h > 0 else 0,
                'object_type': self._classify_object_type(area, w, h)
            }
            detections.append(detection)
        
        processing_time = time.time() - start_time
        
        return {
            'frame_number': frame_number,
            'timestamp': timestamp,
            'detections': detections,
            'detection_count': len(detections),
            'processing_time': processing_time,
            'fps': 1.0 / processing_time if processing_time > 0 else 0,
            'frame_visualization': frame_viz,
            'motion_mask': fg_mask
        }
    
    def _calculate_threat_level(self, area: float, center: Tuple, frame_shape: Tuple) -> str:
        """Calculate threat level based on size and position"""
        height, width = frame_shape[:2]
        
        # Base scoring from area
        if area >= self.threat_thresholds['CRITICAL']:
            base_score = 100
        elif area >= self.threat_thresholds['HIGH']:
            base_score = 75
        elif area >= self.threat_thresholds['MEDIUM']:
            base_score = 50
        else:
            base_score = 25
        
        # Position factor (center areas are more critical)
        center_x, center_y = center
        if (0.25 * width < center_x < 0.75 * width and 
            0.25 * height < center_y < 0.75 * height):
            position_factor = 1.2
        else:
            position_factor = 1.0
        
        final_score = base_score * position_factor
        
        # Convert to threat levels
        if final_score >= 90:
            return 'CRITICAL'
        elif final_score >= 65:
            return 'HIGH'
        elif final_score >= 40:
            return 'MEDIUM'
        else:
            return 'LOW'
    
    def _calculate_confidence(self, area: float, width: int, height: int) -> float:
        """Calculate detection confidence based on size and shape"""
        # Size confidence
        size_conf = min(area / 10000, 1.0)  # Normalize to 0-1
        
        # Shape confidence (aspect ratio close to reasonable objects)
        aspect_ratio = width / height if height > 0 else 0
        if 0.3 <= aspect_ratio <= 3.0:  # Reasonable object proportions
            shape_conf = 1.0
        else:
            shape_conf = 0.7
        
        return (size_conf + shape_conf) / 2
    
    def _classify_object_type(self, area: float, width: int, height: int) -> str:
        """Classify object type based on characteristics"""
        aspect_ratio = width / height if height > 0 else 0
        
        if area > 50000:
            return 'large_vehicle'
        elif area > 15000:
            if 1.5 < aspect_ratio < 4.0:
                return 'vehicle'
            else:
                return 'large_object'
        elif area > 5000:
            if 0.5 < aspect_ratio < 2.0:
                return 'person_vehicle'
            else:
                return 'medium_object'
        else:
            return 'small_object'
    
    def detailed_video_analysis(self, video_path: str, max_frames: int = 20, save_frames: bool = True) -> Dict:
        """Comprehensive frame-by-frame analysis"""
        print(f"\nDETAILED FRAME-BY-FRAME ANALYSIS: {video_path}")
        print("=" * 70)
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': f'Could not open {video_path}'}
        
        # Video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"Video: {width}x{height}, {fps}FPS, {frame_count} frames")
        
        # Select frames for analysis
        frame_indices = np.linspace(0, min(frame_count-1, max_frames*20), max_frames, dtype=int)
        
        # Results container
        results = {
            'video_info': {
                'path': video_path,
                'resolution': f"{width}x{height}",
                'fps': fps,
                'total_frames': frame_count
            },
            'frame_analyses': [],
            'summary': {
                'total_frames_analyzed': 0,
                'total_detections': 0,
                'detection_breakdown': {},
                'threat_summary': {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'LOW': 0},
                'object_types': {},
                'performance': {'avg_fps': 0, 'total_processing_time': 0}
            }
        }
        
        print(f"\nAnalyzing {len(frame_indices)} frames with detailed detection...")
        print("-" * 70)
        
        total_processing_time = 0
        
        for i, frame_idx in enumerate(frame_indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            
            if not ret:
                continue
            
            timestamp = frame_idx / fps
            
            # Perform detailed analysis
            frame_analysis = self.analyze_single_frame(frame, frame_idx, timestamp)
            
            # Update summary
            results['summary']['total_frames_analyzed'] += 1
            results['summary']['total_detections'] += frame_analysis['detection_count']
            total_processing_time += frame_analysis['processing_time']
            
            # Update threat summary
            for detection in frame_analysis['detections']:
                threat_level = detection['threat_level']
                results['summary']['threat_summary'][threat_level] += 1
                
                # Update object types
                obj_type = detection['object_type']
                if obj_type not in results['summary']['object_types']:
                    results['summary']['object_types'][obj_type] = 0
                results['summary']['object_types'][obj_type] += 1
            
            # Save frame visualization if requested
            if save_frames and frame_analysis['detection_count'] > 0:
                frame_filename = f"frame_{frame_idx:04d}_t{timestamp:.1f}s.jpg"
                cv2.imwrite(frame_filename, frame_analysis['frame_visualization'])
                frame_analysis['saved_visualization'] = frame_filename
            
            # Remove large data for JSON serialization
            frame_analysis_clean = frame_analysis.copy()
            frame_analysis_clean.pop('frame_visualization', None)
            frame_analysis_clean.pop('motion_mask', None)
            
            results['frame_analyses'].append(frame_analysis_clean)
            
            # Display detailed frame information
            print(f"\nFRAME {frame_idx:4d} (t={timestamp:5.1f}s):")
            print(f"  Detections: {frame_analysis['detection_count']} | Processing: {frame_analysis['fps']:.1f}FPS")
            
            if frame_analysis['detections']:
                print(f"  DETAILED DETECTIONS:")
                for j, det in enumerate(frame_analysis['detections'][:10]):  # Show first 10
                    bbox = det['bbox']
                    print(f"    [{j+1:2d}] {det['threat_level']:8s} | "
                          f"Box:({bbox['x']:4d},{bbox['y']:4d},{bbox['width']:3d}x{bbox['height']:3d}) | "
                          f"Area:{det['area']:6.0f}px² | "
                          f"Type:{det['object_type']:12s} | "
                          f"Conf:{det['confidence']:.2f}")
                
                if len(frame_analysis['detections']) > 10:
                    print(f"    ... and {len(frame_analysis['detections']) - 10} more detections")
            
            # Progress
            progress = (i + 1) / len(frame_indices) * 100
            print(f"  Progress: {progress:5.1f}%")
        
        cap.release()
        
        # Final summary calculations
        if results['summary']['total_frames_analyzed'] > 0:
            results['summary']['performance']['avg_fps'] = results['summary']['total_frames_analyzed'] / total_processing_time
            results['summary']['performance']['total_processing_time'] = total_processing_time
        
        return results

def main():
    """Run detailed frame-by-frame analysis"""
    analyzer = DetailedFrameAnalyzer()
    
    # Run detailed analysis
    results = analyzer.detailed_video_analysis(
        'videos/Parking_Humans.mp4', 
        max_frames=15,  # Detailed analysis of 15 frames
        save_frames=True
    )
    
    if 'error' in results:
        print(f"Analysis failed: {results['error']}")
        return
    
    # Display comprehensive results
    print(f"\n{'='*70}")
    print("DETAILED FRAME-BY-FRAME ANALYSIS COMPLETE")
    print(f"{'='*70}")
    
    summary = results['summary']
    
    print(f"\nFINAL SUMMARY:")
    print(f"  Total Frames Analyzed: {summary['total_frames_analyzed']}")
    print(f"  Total Detections: {summary['total_detections']}")
    print(f"  Average Processing Speed: {summary['performance']['avg_fps']:.1f} FPS")
    print(f"  Total Processing Time: {summary['performance']['total_processing_time']:.2f}s")
    
    print(f"\nTHREAT LEVEL DISTRIBUTION:")
    for threat, count in summary['threat_summary'].items():
        if count > 0:
            percentage = (count / summary['total_detections']) * 100
            print(f"  {threat:8s}: {count:4d} ({percentage:5.1f}%)")
    
    print(f"\nOBJECT TYPE CLASSIFICATION:")
    for obj_type, count in summary['object_types'].items():
        percentage = (count / summary['total_detections']) * 100
        print(f"  {obj_type:15s}: {count:4d} ({percentage:5.1f}%)")
    
    # Save detailed results
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    results_file = f'detailed_frame_analysis_{timestamp}.json'
    
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\nDetailed analysis saved: {results_file}")
    print("Frame visualizations saved as individual image files")
    
    print(f"\n[+] FRAME-BY-FRAME ANALYSIS COMPLETE!")
    print("[+] Individual detection bounding boxes analyzed")
    print("[+] Threat classifications per detection completed")
    print("[+] Object type classifications generated")
    print("[+] Ready for security assessment!")

if __name__ == "__main__":
    main()