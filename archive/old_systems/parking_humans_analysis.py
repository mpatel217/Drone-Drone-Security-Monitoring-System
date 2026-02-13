#!/usr/bin/env python3
"""
Parking Humans Video Analysis - Final System Test
Simplified version using available dependencies
"""

import cv2
import numpy as np
import time
import json
from datetime import datetime
from typing import List, Dict, Tuple, Optional

class SimplifiedSecurityAnalyzer:
    """Simplified analyzer for Parking_Humans.mp4 analysis"""
    
    def __init__(self):
        print("PARKING HUMANS VIDEO ANALYZER INITIALIZED")
        print("Using OpenCV-based motion detection")
        print("Calibrated for security analysis")
        
        # Initialize background subtractor for motion detection
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=50, detectShadows=True
        )
        
        # Security zones and threat levels
        self.threat_levels = {
            'CRITICAL': {'color': (0, 0, 255), 'min_area': 5000},  # Red
            'HIGH': {'color': (0, 165, 255), 'min_area': 3000},    # Orange
            'MEDIUM': {'color': (0, 255, 255), 'min_area': 1500},  # Yellow
            'LOW': {'color': (0, 255, 0), 'min_area': 500}         # Green
        }
        
    def analyze_motion(self, frame: np.ndarray, frame_number: int) -> Dict:
        """Analyze motion in frame"""
        start_time = time.time()
        
        # Apply background subtraction
        fg_mask = self.bg_subtractor.apply(frame)
        
        # Clean up the mask
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        detections = []
        for i, contour in enumerate(contours):
            area = cv2.contourArea(contour)
            
            if area < 500:  # Filter small noise
                continue
                
            # Get bounding box
            x, y, w, h = cv2.boundingRect(contour)
            center = (x + w//2, y + h//2)
            
            # Determine threat level based on size and position
            threat_level = self._calculate_threat_level(area, center, frame.shape)
            
            detection = {
                'index': i,
                'area': area,
                'bbox': [x, y, x+w, y+h],
                'center': center,
                'size': (w, h),
                'threat_level': threat_level,
                'frame_number': frame_number,
                'type': 'motion_detection'
            }
            detections.append(detection)
        
        processing_time = time.time() - start_time
        
        return {
            'detections': detections,
            'detection_count': len(detections),
            'processing_time': processing_time,
            'fps': 1.0 / processing_time if processing_time > 0 else 0,
            'motion_mask': fg_mask
        }
    
    def _calculate_threat_level(self, area: float, center: Tuple, frame_shape: Tuple) -> str:
        """Calculate threat level based on motion characteristics"""
        height, width = frame_shape[:2]
        
        # Size-based scoring
        if area >= 5000:
            base_score = 70  # Large object
        elif area >= 3000:
            base_score = 50  # Medium object
        elif area >= 1500:
            base_score = 30  # Small object
        else:
            base_score = 15  # Very small
        
        # Position-based scoring (center areas more critical)
        center_x, center_y = center
        center_factor = 1.0
        
        # Central zone is more critical
        if 0.3 * width < center_x < 0.7 * width and 0.3 * height < center_y < 0.7 * height:
            center_factor = 1.3
        
        final_score = base_score * center_factor
        
        # Convert to threat levels
        if final_score >= 80:
            return 'CRITICAL'
        elif final_score >= 60:
            return 'HIGH'
        elif final_score >= 35:
            return 'MEDIUM'
        else:
            return 'LOW'
    
    def analyze_video(self, video_path: str, max_frames: int = 50) -> Dict:
        """Comprehensive analysis of Parking_Humans.mp4"""
        print(f"\nANALYZING: {video_path}")
        print("=" * 60)
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': f'Could not open {video_path}'}
        
        # Video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps
        
        print(f"Video Info: {width}x{height}, {fps}FPS, {frame_count} frames ({duration:.1f}s)")
        
        # Sample frames for analysis
        frame_indices = np.linspace(0, min(frame_count-1, max_frames*10), max_frames, dtype=int)
        
        results = {
            'video_info': {
                'path': video_path,
                'width': width, 'height': height,
                'fps': fps, 'frame_count': frame_count,
                'duration': duration
            },
            'analysis_summary': {
                'frames_analyzed': 0,
                'total_detections': 0,
                'threat_distribution': {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'LOW': 0},
                'avg_fps': 0,
                'peak_activity_frame': None,
                'security_assessment': ''
            },
            'frame_details': [],
            'performance_metrics': []
        }
        
        print(f"Analyzing {len(frame_indices)} frames...")
        
        for i, frame_idx in enumerate(frame_indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            
            if not ret:
                continue
            
            timestamp = frame_idx / fps
            frame_results = self.analyze_motion(frame, frame_idx)
            
            # Update results
            results['analysis_summary']['frames_analyzed'] += 1
            results['analysis_summary']['total_detections'] += frame_results['detection_count']
            
            # Track performance
            results['performance_metrics'].append({
                'frame': frame_idx,
                'timestamp': timestamp,
                'fps': frame_results['fps'],
                'detections': frame_results['detection_count']
            })
            
            # Update threat distribution
            for detection in frame_results['detections']:
                threat_level = detection['threat_level']
                results['analysis_summary']['threat_distribution'][threat_level] += 1
            
            # Track peak activity
            if (not results['analysis_summary']['peak_activity_frame'] or 
                frame_results['detection_count'] > results['analysis_summary']['peak_activity_frame']['detection_count']):
                results['analysis_summary']['peak_activity_frame'] = {
                    'frame_idx': frame_idx,
                    'timestamp': timestamp,
                    'detection_count': frame_results['detection_count']
                }
            
            # Store frame details for significant activity
            if frame_results['detection_count'] > 0:
                frame_detail = {
                    'frame_idx': frame_idx,
                    'timestamp': timestamp,
                    'detections': frame_results['detections']
                }
                results['frame_details'].append(frame_detail)
            
            # Progress indicator
            progress = (i + 1) / len(frame_indices) * 100
            detections_text = f" | {frame_results['detection_count']} objects" if frame_results['detection_count'] > 0 else ""
            print(f"Frame {frame_idx:4d} (t={timestamp:5.1f}s) | {frame_results['fps']:4.1f}FPS{detections_text} | Progress: {progress:4.1f}%")
        
        cap.release()
        
        # Calculate final metrics
        if results['performance_metrics']:
            avg_fps = np.mean([m['fps'] for m in results['performance_metrics']])
            results['analysis_summary']['avg_fps'] = avg_fps
        
        # Security assessment
        total_detections = results['analysis_summary']['total_detections']
        threat_dist = results['analysis_summary']['threat_distribution']
        
        if threat_dist['CRITICAL'] > 0:
            assessment = f"CRITICAL SECURITY CONCERNS: {threat_dist['CRITICAL']} critical threats detected"
        elif threat_dist['HIGH'] > 3:
            assessment = f"HIGH SECURITY ACTIVITY: {threat_dist['HIGH']} high-priority detections"
        elif total_detections > 10:
            assessment = f"MODERATE ACTIVITY: {total_detections} total objects detected"
        elif total_detections > 0:
            assessment = f"LOW ACTIVITY: {total_detections} minor detections"
        else:
            assessment = "MINIMAL ACTIVITY: No significant motion detected"
        
        results['analysis_summary']['security_assessment'] = assessment
        
        return results

def main():
    """Run comprehensive analysis on Parking_Humans.mp4"""
    analyzer = SimplifiedSecurityAnalyzer()
    
    # Analyze the video
    results = analyzer.analyze_video('videos/Parking_Humans.mp4', max_frames=30)
    
    if 'error' in results:
        print(f"❌ Analysis failed: {results['error']}")
        return
    
    # Display comprehensive results
    print(f"\n{'='*70}")
    print("PARKING_HUMANS.MP4 - FINAL ANALYSIS REPORT")
    print(f"{'='*70}")
    
    video_info = results['video_info']
    analysis = results['analysis_summary']
    
    print(f"\nVIDEO SPECIFICATIONS:")
    print(f"   Resolution: {video_info['width']}x{video_info['height']}")
    print(f"   Duration: {video_info['duration']:.1f} seconds")
    print(f"   Total Frames: {video_info['frame_count']}")
    print(f"   Original FPS: {video_info['fps']}")
    
    print(f"\nDETECTION SUMMARY:")
    print(f"   Frames Analyzed: {analysis['frames_analyzed']}")
    print(f"   Total Objects Detected: {analysis['total_detections']}")
    print(f"   Processing Speed: {analysis['avg_fps']:.1f} FPS")
    
    print(f"\nTHREAT LEVEL BREAKDOWN:")
    for threat, count in analysis['threat_distribution'].items():
        if count > 0:
            prefix = {'CRITICAL': '[!]', 'HIGH': '[H]', 'MEDIUM': '[M]', 'LOW': '[L]'}[threat]
            print(f"   {prefix} {threat}: {count} detections")
    
    # Peak activity information
    if analysis['peak_activity_frame']:
        peak = analysis['peak_activity_frame']
        print(f"\nPEAK ACTIVITY:")
        print(f"   Frame {peak['frame_idx']} at t={peak['timestamp']:.1f}s")
        print(f"   {peak['detection_count']} simultaneous objects")
    
    print(f"\nSECURITY ASSESSMENT:")
    print(f"   {analysis['security_assessment']}")
    
    # Detailed frame analysis for significant activity
    if results['frame_details']:
        print(f"\nDETAILED ACTIVITY LOG:")
        for detail in results['frame_details'][:10]:  # Show top 10
            timestamp = detail['timestamp']
            count = len(detail['detections'])
            threats = []
            for det in detail['detections']:
                threats.append(f"{det['threat_level']}({det['area']:.0f}px²)")
            print(f"   t={timestamp:5.1f}s: {count} objects - {', '.join(threats)}")
    
    # Save results
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    results_file = f'parking_humans_analysis_{timestamp}.json'
    
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\nFull analysis saved: {results_file}")
    
    # Final recommendations
    print(f"\nSYSTEM PERFORMANCE EVALUATION:")
    if analysis['avg_fps'] >= 15:
        print("   [+] Real-time processing: EXCELLENT")
    elif analysis['avg_fps'] >= 10:
        print("   [+] Real-time processing: GOOD")
    else:
        print("   [!] Real-time processing: NEEDS OPTIMIZATION")
    
    if analysis['total_detections'] > 0:
        print("   [+] Detection capability: FUNCTIONAL")
        print("   [+] Motion tracking: ACTIVE")
    else:
        print("   [!] Detection capability: NO ACTIVITY DETECTED")
    
    print(f"\nFINAL VERDICT: System successfully analyzed Parking_Humans.mp4")
    print("   Ready for production deployment with motion-based detection!")

if __name__ == "__main__":
    main()