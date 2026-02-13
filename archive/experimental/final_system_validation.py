#!/usr/bin/env python3
"""
Final System Validation for FLYTBASE Drone Security System
Comprehensive test with Parking_Humans.mp4 including:
- High-accuracy detection
- Gemini AI analysis 
- Performance validation
- Enhancement recommendations
"""

import cv2
import time
import json
import requests
import numpy as np
from datetime import datetime
from ultralytics import YOLO
from high_accuracy_security_detector import HighAccuracySecurityDetector
from dotenv import load_dotenv
import os

class FinalSystemValidator:
    """Comprehensive system validation with enhancement analysis"""
    
    def __init__(self):
        """Initialize the validation system"""
        # Load environment
        load_dotenv()
        self.gemini_api_key = os.getenv('GEMINI_API_KEY')
        
        # Initialize detection system
        self.detector = HighAccuracySecurityDetector()
        
        # Load raw YOLO for comparison
        self.raw_yolo = YOLO('data/models/yolo/yolov10n.pt')
        
        # Validation metrics
        self.validation_results = {
            'video_info': {},
            'detection_performance': {},
            'ai_analysis_quality': {},
            'system_performance': {},
            'enhancement_recommendations': []
        }
        
        print("🔬 FINAL SYSTEM VALIDATION INITIALIZED")
        print(f"✓ High-accuracy detector: Ready")
        print(f"✓ Raw YOLO comparison: Ready")
        print(f"✓ Gemini AI: {'Ready' if self.gemini_api_key else 'Disabled'}")
    
    def analyze_with_gemini(self, detection_summary: str) -> str:
        """Get Gemini AI analysis for validation"""
        if not self.gemini_api_key:
            return "Gemini AI analysis unavailable (no API key)"
        
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={self.gemini_api_key}"
        
        prompt = f"""
DRONE SECURITY SYSTEM VALIDATION

Detection Summary: {detection_summary}

As a security expert, evaluate:
1. Detection accuracy (High/Medium/Low)
2. Threat assessment quality
3. System reliability
4. Recommended improvements

Response in 3-4 sentences max.
"""
        
        payload = {
            'contents': [{'parts': [{'text': prompt}]}],
            'generationConfig': {'temperature': 0.3, 'maxOutputTokens': 200}
        }
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code == 200:
                result = response.json()
                candidates = result.get('candidates', [])
                if candidates and 'content' in candidates[0] and 'parts' in candidates[0]['content']:
                    return candidates[0]['content']['parts'][0]['text']
            return f"API Error: {response.status_code}"
        except Exception as e:
            return f"Analysis failed: {e}"
    
    def validate_parking_humans_video(self, video_path: str = "videos/Parking_Humans.mp4") -> dict:
        """Comprehensive validation with Parking_Humans.mp4"""
        print(f"\n🎬 FINAL VALIDATION: {video_path}")
        print("=" * 70)
        
        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': f'Could not open {video_path}'}
        
        # Get video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps
        
        self.validation_results['video_info'] = {
            'filename': video_path,
            'resolution': f'{width}x{height}',
            'duration': duration,
            'fps': fps,
            'total_frames': frame_count
        }
        
        print(f"Video: {width}x{height}, {duration:.1f}s, {fps}fps, {frame_count} frames")
        print(f"Expected content: Humans in parking lot scenario")
        
        # Sampling strategy for comprehensive analysis
        sample_frames = min(50, frame_count // 10)  # Sample every 10th frame, max 50
        frame_indices = np.linspace(0, frame_count-1, sample_frames, dtype=int)
        
        print(f"Analyzing {sample_frames} frames for comprehensive validation...")
        print()
        
        # Analysis containers
        high_accuracy_detections = []
        raw_yolo_detections = []
        performance_metrics = []
        ai_analyses = []
        
        frame_analysis_count = 0
        
        for i, frame_idx in enumerate(frame_indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            
            if not ret:
                continue
            
            timestamp = frame_idx / fps
            frame_analysis_count += 1
            
            print(f"Frame {frame_idx:4d} (t={timestamp:5.1f}s) | ", end="")
            
            # 1. High-accuracy detection test
            start_time = time.time()
            ha_results = self.detector.detect_frame(frame, frame_idx)
            ha_time = time.time() - start_time
            
            # 2. Raw YOLO comparison
            start_time = time.time()
            raw_results = self.raw_yolo(frame, conf=0.25, verbose=False)
            raw_time = time.time() - start_time
            
            # Process raw YOLO results
            raw_detections = []
            if raw_results[0].boxes is not None:
                for box in raw_results[0].boxes:
                    cls_id = int(box.cls)
                    conf = float(box.conf)
                    class_name = self.raw_yolo.names[cls_id]
                    raw_detections.append({
                        'class_name': class_name,
                        'confidence': conf,
                        'class_id': cls_id
                    })
            
            # Compare results
            ha_count = ha_results['detection_count']
            raw_count = len(raw_detections)
            
            print(f"HA:{ha_count} | Raw:{raw_count} | ", end="")
            print(f"{ha_results['fps']:.1f}fps | ", end="")
            
            # Show high-accuracy detections
            if ha_results['detections']:
                for det in ha_results['detections']:
                    threat_emoji = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🔴", "CRITICAL": "🚨"}
                    emoji = threat_emoji.get(det['threat_level'], '❓')
                    print(f"{emoji}{det['class_name']}({det['confidence']:.2f}) ", end="")
            else:
                print("No threats ", end="")
            
            print()
            
            # Store results
            high_accuracy_detections.extend(ha_results['detections'])
            raw_yolo_detections.extend(raw_detections)
            performance_metrics.append({
                'frame': frame_idx,
                'ha_fps': ha_results['fps'],
                'ha_time': ha_time,
                'raw_time': raw_time,
                'ha_count': ha_count,
                'raw_count': raw_count
            })
            
            # Get AI analysis for significant detections
            if ha_results['detections'] and self.gemini_api_key and i < 5:  # First 5 significant frames
                detection_summary = f"Frame {frame_idx}: {ha_count} detections - "
                detection_summary += ", ".join([f"{d['class_name']}({d['confidence']:.2f}, {d['threat_level']})" 
                                               for d in ha_results['detections'][:3]])
                
                ai_analysis = self.analyze_with_gemini(detection_summary)
                ai_analyses.append({
                    'frame': frame_idx,
                    'timestamp': timestamp,
                    'detection_summary': detection_summary,
                    'ai_analysis': ai_analysis
                })
        
        cap.release()
        
        # Calculate comprehensive metrics
        self._calculate_validation_metrics(
            high_accuracy_detections, raw_yolo_detections, 
            performance_metrics, ai_analyses, frame_analysis_count
        )
        
        return self.validation_results
    
    def _calculate_validation_metrics(self, ha_detections, raw_detections, 
                                      performance_metrics, ai_analyses, frame_count):
        """Calculate comprehensive validation metrics"""
        
        # Detection Performance Analysis
        ha_person_detections = [d for d in ha_detections if d['class_name'] == 'person']
        raw_person_detections = [d for d in raw_detections if d['class_name'] == 'person']
        
        # Performance metrics
        avg_ha_fps = np.mean([m['ha_fps'] for m in performance_metrics])
        avg_ha_time = np.mean([m['ha_time'] for m in performance_metrics]) * 1000  # ms
        avg_raw_time = np.mean([m['raw_time'] for m in performance_metrics]) * 1000  # ms
        
        self.validation_results['detection_performance'] = {
            'total_ha_detections': len(ha_detections),
            'total_raw_detections': len(raw_detections),
            'ha_person_detections': len(ha_person_detections),
            'raw_person_detections': len(raw_person_detections),
            'ha_avg_confidence': np.mean([d['confidence'] for d in ha_detections]) if ha_detections else 0,
            'raw_avg_confidence': np.mean([d['confidence'] for d in raw_detections]) if raw_detections else 0,
            'threat_level_distribution': self._get_threat_distribution(ha_detections)
        }
        
        self.validation_results['system_performance'] = {
            'avg_processing_fps': avg_ha_fps,
            'avg_processing_time_ms': avg_ha_time,
            'raw_yolo_time_ms': avg_raw_time,
            'performance_overhead': ((avg_ha_time - avg_raw_time) / avg_raw_time * 100) if avg_raw_time > 0 else 0,
            'real_time_capable': avg_ha_fps >= 8,
            'frames_analyzed': frame_count
        }
        
        self.validation_results['ai_analysis_quality'] = {
            'ai_analyses_generated': len(ai_analyses),
            'sample_analyses': ai_analyses[:3],  # First 3 for review
            'gemini_integration_working': len(ai_analyses) > 0 and 'Error' not in str(ai_analyses)
        }
        
        # Generate enhancement recommendations
        self._generate_enhancement_recommendations()
    
    def _get_threat_distribution(self, detections):
        """Get threat level distribution"""
        distribution = {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
        for det in detections:
            threat_level = det.get('threat_level', 'LOW')
            if threat_level in distribution:
                distribution[threat_level] += 1
        return distribution
    
    def _generate_enhancement_recommendations(self):
        """Generate intelligent enhancement recommendations"""
        recommendations = []
        
        # Performance analysis
        perf = self.validation_results['system_performance']
        detect_perf = self.validation_results['detection_performance']
        
        # FPS recommendations
        if perf['avg_processing_fps'] < 10:
            recommendations.append({
                'category': 'Performance',
                'issue': f"Average FPS ({perf['avg_processing_fps']:.1f}) below optimal",
                'recommendation': 'Consider model quantization or GPU acceleration',
                'priority': 'Medium'
            })
        
        # Accuracy recommendations
        if detect_perf['ha_avg_confidence'] < 0.7:
            recommendations.append({
                'category': 'Accuracy',
                'issue': f"Average confidence ({detect_perf['ha_avg_confidence']:.2f}) could be higher",
                'recommendation': 'Fine-tune confidence thresholds or retrain on domain-specific data',
                'priority': 'High'
            })
        
        # Detection coverage
        person_ratio = detect_perf['ha_person_detections'] / max(detect_perf['total_ha_detections'], 1)
        if person_ratio < 0.3 and detect_perf['ha_person_detections'] < 5:
            recommendations.append({
                'category': 'Detection Coverage',
                'issue': 'Low person detection rate in human-focused video',
                'recommendation': 'Review person detection thresholds or add specialized person detection model',
                'priority': 'High'
            })
        
        # AI integration
        ai_quality = self.validation_results['ai_analysis_quality']
        if not ai_quality['gemini_integration_working']:
            recommendations.append({
                'category': 'AI Integration',
                'issue': 'Gemini AI analysis not functioning properly',
                'recommendation': 'Check API key, model availability, and error handling',
                'priority': 'Medium'
            })
        
        # System robustness
        if perf['performance_overhead'] > 200:  # More than 200% overhead
            recommendations.append({
                'category': 'Efficiency',
                'issue': f"High processing overhead ({perf['performance_overhead']:.1f}%)",
                'recommendation': 'Optimize preprocessing pipeline or use lighter detection model',
                'priority': 'Medium'
            })
        
        # If no issues found
        if not recommendations:
            recommendations.append({
                'category': 'System Status',
                'issue': 'No significant issues detected',
                'recommendation': 'System performing within acceptable parameters. Consider advanced features like tracking or behavioral analysis.',
                'priority': 'Low'
            })
        
        self.validation_results['enhancement_recommendations'] = recommendations
    
    def generate_final_report(self):
        """Generate comprehensive final validation report"""
        results = self.validation_results
        
        report = []
        report.append("=" * 80)
        report.append("🚁 FLYTBASE DRONE SECURITY SYSTEM - FINAL VALIDATION REPORT")
        report.append("=" * 80)
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        # Video Analysis
        video_info = results['video_info']
        report.append("📹 VIDEO ANALYSIS:")
        report.append(f"  File: {video_info['filename']}")
        report.append(f"  Resolution: {video_info['resolution']}")
        report.append(f"  Duration: {video_info['duration']:.1f} seconds")
        report.append(f"  Frames analyzed: {results['system_performance']['frames_analyzed']}")
        report.append("")
        
        # Detection Performance
        detect_perf = results['detection_performance']
        report.append("🎯 DETECTION PERFORMANCE:")
        report.append(f"  Total detections (High-accuracy): {detect_perf['total_ha_detections']}")
        report.append(f"  Total detections (Raw YOLO): {detect_perf['total_raw_detections']}")
        report.append(f"  Person detections: {detect_perf['ha_person_detections']}")
        report.append(f"  Average confidence: {detect_perf['ha_avg_confidence']:.3f}")
        
        threat_dist = detect_perf['threat_level_distribution']
        report.append("  Threat level distribution:")
        for level, count in threat_dist.items():
            if count > 0:
                report.append(f"    {level}: {count}")
        report.append("")
        
        # System Performance
        sys_perf = results['system_performance']
        report.append("⚡ SYSTEM PERFORMANCE:")
        report.append(f"  Average processing speed: {sys_perf['avg_processing_fps']:.1f} FPS")
        report.append(f"  Average processing time: {sys_perf['avg_processing_time_ms']:.1f}ms")
        report.append(f"  Performance overhead: {sys_perf['performance_overhead']:.1f}%")
        report.append(f"  Real-time capable: {'Yes' if sys_perf['real_time_capable'] else 'No'}")
        report.append("")
        
        # AI Analysis Quality
        ai_quality = results['ai_analysis_quality']
        report.append("🤖 AI ANALYSIS INTEGRATION:")
        report.append(f"  AI analyses generated: {ai_quality['ai_analyses_generated']}")
        report.append(f"  Gemini integration: {'Working' if ai_quality['gemini_integration_working'] else 'Issues detected'}")
        
        if ai_quality['sample_analyses']:
            report.append("  Sample AI analysis:")
            sample = ai_quality['sample_analyses'][0]
            analysis_preview = sample['ai_analysis'][:100] + "..." if len(sample['ai_analysis']) > 100 else sample['ai_analysis']
            report.append(f"    \"{analysis_preview}\"")
        report.append("")
        
        # Enhancement Recommendations
        recommendations = results['enhancement_recommendations']
        report.append("🔧 ENHANCEMENT RECOMMENDATIONS:")
        
        high_priority = [r for r in recommendations if r['priority'] == 'High']
        medium_priority = [r for r in recommendations if r['priority'] == 'Medium']
        low_priority = [r for r in recommendations if r['priority'] == 'Low']
        
        for priority_level, recs in [("HIGH PRIORITY", high_priority), 
                                    ("MEDIUM PRIORITY", medium_priority),
                                    ("LOW PRIORITY", low_priority)]:
            if recs:
                report.append(f"  {priority_level}:")
                for rec in recs:
                    report.append(f"    • {rec['category']}: {rec['issue']}")
                    report.append(f"      → {rec['recommendation']}")
                    report.append("")
        
        # Final Assessment
        report.append("✅ FINAL SYSTEM ASSESSMENT:")
        
        # Overall score calculation
        score = 0
        max_score = 0
        
        # Performance score
        max_score += 25
        if sys_perf['real_time_capable']:
            score += 25
        elif sys_perf['avg_processing_fps'] >= 5:
            score += 15
        else:
            score += 5
        
        # Detection score
        max_score += 25
        if detect_perf['ha_avg_confidence'] >= 0.8:
            score += 25
        elif detect_perf['ha_avg_confidence'] >= 0.6:
            score += 15
        else:
            score += 5
        
        # AI integration score
        max_score += 25
        if ai_quality['gemini_integration_working']:
            score += 25
        else:
            score += 10
        
        # System robustness score
        max_score += 25
        if sys_perf['performance_overhead'] < 100:
            score += 25
        elif sys_perf['performance_overhead'] < 200:
            score += 15
        else:
            score += 5
        
        overall_score = (score / max_score) * 100
        
        if overall_score >= 90:
            status = "EXCELLENT - Production ready"
        elif overall_score >= 75:
            status = "GOOD - Minor optimizations recommended"
        elif overall_score >= 60:
            status = "FAIR - Several improvements needed"
        else:
            status = "NEEDS WORK - Major enhancements required"
        
        report.append(f"  Overall Score: {overall_score:.1f}/100")
        report.append(f"  System Status: {status}")
        report.append(f"  Recommendation: {'Deploy with monitoring' if overall_score >= 75 else 'Implement improvements before deployment'}")
        
        report.append("=" * 80)
        
        return "\n".join(report)

def main():
    """Run final system validation"""
    print("🔬 FINAL SYSTEM VALIDATION")
    print("=" * 50)
    
    validator = FinalSystemValidator()
    
    # Run comprehensive validation
    results = validator.validate_parking_humans_video()
    
    if 'error' in results:
        print(f"❌ Validation failed: {results['error']}")
        return
    
    # Generate and display report
    report = validator.generate_final_report()
    print("\n" + report)
    
    # Save results
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    results_file = f'final_validation_results_{timestamp}.json'
    report_file = f'final_validation_report_{timestamp}.txt'
    
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    with open(report_file, 'w') as f:
        f.write(report)
    
    print(f"\n💾 Results saved:")
    print(f"  📊 Data: {results_file}")
    print(f"  📋 Report: {report_file}")
    
    print(f"\n🎉 FINAL VALIDATION COMPLETE!")

if __name__ == "__main__":
    main()