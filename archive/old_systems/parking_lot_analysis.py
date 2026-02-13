#!/usr/bin/env python3
"""
Enhanced parking lot analysis with adjusted parameters for this specific video
"""

import cv2
import torch
import numpy as np
from ultralytics import YOLO
import json
from datetime import datetime

class ParkingLotAnalyzer:
    """Specialized analyzer for parking lot footage"""
    
    def __init__(self):
        """Initialize with parking-lot specific parameters"""
        # Load YOLO model
        self.model = YOLO('data/models/yolo/yolov10n.pt')
        
        # Parking-lot specific classes (including misclassifications)
        self.PARKING_CLASSES = {
            # Primary vehicle classes
            2: 'car',
            3: 'motorcycle', 
            5: 'bus',
            7: 'truck',
            1: 'bicycle',
            0: 'person',
            
            # Common misclassifications in parking lots
            62: 'tv',  # Cars often detected as TVs due to rectangular windshields
            67: 'cell phone',  # Sometimes small objects
            72: 'tv',  # Alternative TV class
        }
        
        # Adjusted confidence thresholds for parking lot scenario
        self.CAR_CONFIDENCE = 0.4    # Lower for actual cars
        self.TV_AS_CAR_CONFIDENCE = 0.15  # Very low for TV misclassifications
        self.PERSON_CONFIDENCE = 0.5  # Medium for people
        self.MIN_VEHICLE_AREA = 1000  # Minimum area for vehicles
        
    def analyze_frame(self, frame, frame_number=0):
        """Analyze a single frame for parking lot objects"""
        results = self.model(frame, conf=0.1, verbose=False)  # Very low initial threshold
        detections = results[0].boxes
        
        parking_objects = []
        
        if detections is not None and len(detections) > 0:
            for box in detections:
                conf = float(box.conf)
                cls_id = int(box.cls)
                bbox = box.xyxy[0].tolist()
                
                # Calculate object properties
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                area = width * height
                center = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
                
                # Original class name
                original_class = self.model.names[cls_id]
                
                # Determine if this is a parking-lot relevant object
                detected_object = None
                
                if cls_id in [2, 7, 5]:  # car, truck, bus
                    if conf >= self.CAR_CONFIDENCE and area >= self.MIN_VEHICLE_AREA:
                        detected_object = {
                            'type': 'vehicle',
                            'class_name': self.PARKING_CLASSES[cls_id],
                            'confidence': conf,
                            'detection_quality': 'high'
                        }
                
                elif cls_id == 0:  # person
                    if conf >= self.PERSON_CONFIDENCE:
                        detected_object = {
                            'type': 'person',
                            'class_name': 'person',
                            'confidence': conf,
                            'detection_quality': 'high'
                        }
                
                elif cls_id == 62 and original_class == 'tv':  # TV misclassified as car
                    if conf >= self.TV_AS_CAR_CONFIDENCE and area >= self.MIN_VEHICLE_AREA:
                        # Check aspect ratio to confirm it could be a car
                        aspect_ratio = width / height if height > 0 else 0
                        if 1.2 < aspect_ratio < 3.0:  # Car-like aspect ratio
                            detected_object = {
                                'type': 'vehicle_likely',
                                'class_name': 'car (detected as TV)',
                                'confidence': conf,
                                'detection_quality': 'medium_misclassified'
                            }
                
                if detected_object:
                    detected_object.update({
                        'frame_number': frame_number,
                        'bbox': bbox,
                        'center': center,
                        'area': area,
                        'size': (width, height),
                        'aspect_ratio': width / height if height > 0 else 0,
                        'original_detection': {
                            'class_id': cls_id,
                            'class_name': original_class,
                            'confidence': conf
                        }
                    })
                    parking_objects.append(detected_object)
        
        return parking_objects
    
    def analyze_parking_lot_video(self, video_path, sample_frames=50):
        """Analyze parking lot video comprehensively"""
        print("=" * 70)
        print("🚗 ENHANCED PARKING LOT ANALYSIS")
        print("=" * 70)
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': f'Could not open {video_path}'}
        
        # Get video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 23
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps
        
        print(f"Video: {video_path}")
        print(f"Properties: {width}x{height}, {duration:.1f}s, {fps}fps")
        print(f"Will analyze {sample_frames} frames")
        print()
        
        # Sample frames throughout the video
        frame_indices = np.linspace(0, min(frame_count-1, sample_frames*20), sample_frames, dtype=int)
        
        all_detections = []
        detection_summary = {
            'vehicles': 0,
            'people': 0,
            'likely_vehicles': 0,
            'frames_with_activity': 0
        }
        
        print("Frame-by-frame analysis:")
        print("-" * 50)
        
        for i, frame_idx in enumerate(frame_indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            
            if not ret:
                continue
                
            timestamp = frame_idx / fps
            detections = self.analyze_frame(frame, frame_idx)
            
            # Print real-time progress
            print(f"Frame {frame_idx:4d} (t={timestamp:5.1f}s): ", end="")
            
            if detections:
                vehicles = [d for d in detections if d['type'] in ['vehicle', 'vehicle_likely']]
                people = [d for d in detections if d['type'] == 'person']
                
                activity_str = []
                if vehicles:
                    activity_str.append(f"{len(vehicles)} vehicle(s)")
                if people:
                    activity_str.append(f"{len(people)} person(s)")
                
                print(" | ".join(activity_str))
                
                # Show details for significant detections
                for det in detections:
                    if det['confidence'] > 0.2:  # Only show higher confidence ones
                        quality = det['detection_quality']
                        print(f"    {det['class_name']}: {det['confidence']:.2f} conf ({quality})")
                
                detection_summary['frames_with_activity'] += 1
                detection_summary['vehicles'] += len([d for d in detections if d['type'] == 'vehicle'])
                detection_summary['people'] += len([d for d in detections if d['type'] == 'person'])
                detection_summary['likely_vehicles'] += len([d for d in detections if d['type'] == 'vehicle_likely'])
                
                # Add timestamp to detections
                for det in detections:
                    det['timestamp'] = timestamp
                    all_detections.append(det)
            else:
                print("No activity detected")
        
        cap.release()
        
        # Generate comprehensive report
        print()
        print("=" * 70)
        print("📊 PARKING LOT ANALYSIS RESULTS")
        print("=" * 70)
        
        print(f"Total frames analyzed: {len(frame_indices)}")
        print(f"Frames with activity: {detection_summary['frames_with_activity']}")
        print(f"Activity rate: {detection_summary['frames_with_activity']/len(frame_indices)*100:.1f}%")
        print()
        
        print("OBJECT DETECTION SUMMARY:")
        print(f"  🚗 Confirmed vehicles: {detection_summary['vehicles']}")
        print(f"  🚗 Likely vehicles (misclassified): {detection_summary['likely_vehicles']}")
        print(f"  👤 People: {detection_summary['people']}")
        
        total_vehicles = detection_summary['vehicles'] + detection_summary['likely_vehicles']
        print(f"  📊 Total vehicle detections: {total_vehicles}")
        print()
        
        # Detailed analysis
        if all_detections:
            print("CONFIDENCE ANALYSIS:")
            confidences = [d['confidence'] for d in all_detections]
            print(f"  Confidence range: {min(confidences):.3f} - {max(confidences):.3f}")
            print(f"  Average confidence: {np.mean(confidences):.3f}")
            
            # Group by type
            by_type = {}
            for det in all_detections:
                det_type = det['type']
                if det_type not in by_type:
                    by_type[det_type] = []
                by_type[det_type].append(det)
            
            print()
            print("DETECTION BREAKDOWN:")
            for det_type, dets in by_type.items():
                print(f"  {det_type}: {len(dets)} detections")
                classes = [d['class_name'] for d in dets]
                unique_classes = list(set(classes))
                print(f"    Classes: {', '.join(unique_classes)}")
                avg_conf = np.mean([d['confidence'] for d in dets])
                print(f"    Average confidence: {avg_conf:.3f}")
                print()
        
        # Save results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        results_file = f'parking_lot_enhanced_{timestamp}.json'
        
        results = {
            'video_info': {
                'path': video_path,
                'resolution': f'{width}x{height}',
                'duration': duration,
                'fps': fps,
                'frames_analyzed': len(frame_indices)
            },
            'detection_summary': detection_summary,
            'all_detections': all_detections,
            'analysis_params': {
                'car_confidence_threshold': self.CAR_CONFIDENCE,
                'tv_as_car_threshold': self.TV_AS_CAR_CONFIDENCE,
                'person_threshold': self.PERSON_CONFIDENCE,
                'min_vehicle_area': self.MIN_VEHICLE_AREA
            }
        }
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        print(f"Detailed results saved: {results_file}")
        print()
        print("=" * 70)
        print("✅ PARKING LOT ANALYSIS COMPLETE")
        print("=" * 70)
        
        return results

def main():
    analyzer = ParkingLotAnalyzer()
    results = analyzer.analyze_parking_lot_video('videos/parking_lot.mp4', sample_frames=100)
    
    if 'error' not in results:
        print()
        print("🎯 KEY INSIGHTS:")
        
        total_vehicles = results['detection_summary']['vehicles'] + results['detection_summary']['likely_vehicles']
        
        if total_vehicles > 0:
            print(f"✅ VEHICLES DETECTED: {total_vehicles} vehicle detections found")
            print("✅ PARKING LOT IS ACTIVE: Contains parked vehicles")
            
            if results['detection_summary']['likely_vehicles'] > 0:
                print(f"⚠️  MISCLASSIFICATION NOTE: {results['detection_summary']['likely_vehicles']} vehicles detected as 'TV' objects")
                print("   This is common with YOLO when vehicles have reflective surfaces")
        else:
            print("ℹ️  NO VEHICLES DETECTED: Parking lot appears empty or detection thresholds too high")
        
        if results['detection_summary']['people'] > 0:
            print(f"👥 PEOPLE DETECTED: {results['detection_summary']['people']} person detections")
        
        activity_rate = results['detection_summary']['frames_with_activity'] / results['video_info']['frames_analyzed'] * 100
        print(f"📊 ACTIVITY LEVEL: {activity_rate:.1f}% of frames contain detectable objects")

if __name__ == "__main__":
    main()