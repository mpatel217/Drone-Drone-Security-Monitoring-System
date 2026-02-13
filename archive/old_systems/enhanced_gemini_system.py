#!/usr/bin/env python3
"""
Enhanced FLYTBASE Drone Security System with Gemini AI Integration
Uses environment variables for API key configuration
"""

import os
from dotenv import load_dotenv
from integrated_drone_security_system import DroneSecuritySystem
from ai_analysis_module import GeminiAIAnalyzer
import json
import time
from datetime import datetime
from typing import Dict

def load_environment():
    """Load environment variables from .env file"""
    load_dotenv()
    return {
        'gemini_api_key': os.getenv('GEMINI_API_KEY'),
        'drone_security_mode': os.getenv('DRONE_SECURITY_MODE', 'PRODUCTION'),
        'log_level': os.getenv('LOG_LEVEL', 'INFO'),
        'target_fps': int(os.getenv('TARGET_FPS', '15')),
        'person_threshold': float(os.getenv('PERSON_CONFIDENCE_THRESHOLD', '0.65')),
        'vehicle_threshold': float(os.getenv('VEHICLE_CONFIDENCE_THRESHOLD', '0.75'))
    }

class EnhancedDroneSecuritySystem(DroneSecuritySystem):
    """Enhanced system with Gemini AI integration"""
    
    def __init__(self):
        # Load environment configuration
        self.config = load_environment()
        
        # Initialize with Gemini API key
        super().__init__(gemini_api_key=self.config['gemini_api_key'])
        
        # Initialize Gemini analyzer
        self.ai_analyzer = GeminiAIAnalyzer(api_key=self.config['gemini_api_key'])
        
        print(f"🔧 System Mode: {self.config['drone_security_mode']}")
        print(f"🎯 Target FPS: {self.config['target_fps']}")
        print(f"👤 Person Threshold: {self.config['person_threshold']}")
        print(f"🚗 Vehicle Threshold: {self.config['vehicle_threshold']}")
    
    def enhanced_scenario_analysis(self, scenario_id: str) -> Dict:
        """Process scenario with enhanced Gemini AI analysis"""
        print(f"\n🤖 ENHANCED AI ANALYSIS - SCENARIO: {scenario_id}")
        print("=" * 70)
        
        # Get base scenario results
        results = self.process_scenario(scenario_id)
        
        if 'error' in results:
            return results
        
        # Add AI analysis for each alert
        enhanced_alerts = []
        
        for frame_result in results['frames_processed']:
            for alert_data in frame_result['alerts']:
                if alert_data and isinstance(alert_data, dict):
                    # Get AI analysis for this alert
                    detection = frame_result['analysis']['detections'][0] if frame_result['analysis']['detections'] else {}
                    telemetry = frame_result['frame']['telemetry']
                    
                    ai_analysis = self.ai_analyzer.analyze_security_threat(detection, telemetry)
                    
                    # Enhance alert with AI analysis
                    enhanced_alert = alert_data.copy()
                    enhanced_alert['ai_analysis'] = ai_analysis
                    enhanced_alert['ai_timestamp'] = datetime.now().isoformat()
                    
                    enhanced_alerts.append(enhanced_alert)
                    
                    print(f"\n🔍 AI ANALYSIS FOR ALERT:")
                    print(f"Alert Type: {enhanced_alert.get('alert_type', 'Unknown')}")
                    print(f"Threat Level: {enhanced_alert.get('threat_level', 'Unknown')}")
                    print(f"🤖 Gemini Analysis: {ai_analysis}")
        
        # Get scenario-level AI analysis
        scenario_ai_analysis = self.ai_analyzer.batch_analyze_scenario(results)
        
        print(f"\n📊 SCENARIO-LEVEL AI ANALYSIS:")
        print(f"🤖 {scenario_ai_analysis.get('scenario_analysis', 'Analysis unavailable')}")
        
        # Add AI enhancements to results
        results['ai_enhancements'] = {
            'enhanced_alerts': enhanced_alerts,
            'scenario_analysis': scenario_ai_analysis,
            'ai_analyzer_status': 'active' if self.ai_analyzer.enabled else 'disabled',
            'total_ai_analyses': len(enhanced_alerts) + 1
        }
        
        return results

def test_gemini_integration():
    """Test Gemini AI integration with realistic scenarios"""
    print("🚀 TESTING ENHANCED GEMINI AI INTEGRATION")
    print("=" * 80)
    
    # Initialize enhanced system
    system = EnhancedDroneSecuritySystem()
    
    # Test individual AI analysis first
    print("\n🧪 TESTING INDIVIDUAL AI ANALYSIS:")
    print("-" * 50)
    
    test_detection = {
        'class_name': 'person',
        'confidence': 0.89,
        'threat_level': 'HIGH',
        'area': 18500,
        'type': 'confirmed'
    }
    
    test_telemetry = {
        'zone': 'SECURE_BUILDING',
        'location': (40.7132, -74.0052),
        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'drone_id': 'DRONE_01',
        'weather_condition': 'Clear'
    }
    
    ai_analysis = system.ai_analyzer.analyze_security_threat(test_detection, test_telemetry)
    print(f"🤖 Sample AI Analysis: {ai_analysis}")
    
    # Test enhanced scenario processing
    print(f"\n{'='*80}")
    print("🎬 ENHANCED SCENARIO TESTING WITH GEMINI AI")
    print(f"{'='*80}")
    
    # Test one scenario with full AI enhancement
    scenario_id = 'scenario_001'  # Gate entrance vehicle
    enhanced_results = system.enhanced_scenario_analysis(scenario_id)
    
    # Save enhanced results
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    enhanced_file = f'enhanced_gemini_results_{scenario_id}_{timestamp}.json'
    
    with open(enhanced_file, 'w') as f:
        json.dump(enhanced_results, f, indent=2, default=str)
    
    print(f"\n💾 Enhanced results saved: {enhanced_file}")
    
    # Display summary
    ai_enhancements = enhanced_results.get('ai_enhancements', {})
    
    print(f"\n📊 GEMINI AI INTEGRATION SUMMARY:")
    print(f"✅ AI Analyzer Status: {ai_enhancements.get('ai_analyzer_status', 'Unknown')}")
    print(f"🔍 Total AI Analyses: {ai_enhancements.get('total_ai_analyses', 0)}")
    print(f"🚨 Enhanced Alerts: {len(ai_enhancements.get('enhanced_alerts', []))}")
    print(f"📋 Scenario Analysis: {'Available' if ai_enhancements.get('scenario_analysis') else 'Unavailable'}")
    
    return enhanced_results

def demo_api_key_integration():
    """Demonstrate that the API key is properly loaded"""
    config = load_environment()
    
    print("🔑 API KEY CONFIGURATION:")
    print(f"Gemini API Key: {'✅ Loaded' if config['gemini_api_key'] else '❌ Not found'}")
    if config['gemini_api_key']:
        key_preview = config['gemini_api_key'][:10] + "..." + config['gemini_api_key'][-4:]
        print(f"Key Preview: {key_preview}")
    print(f"System Mode: {config['drone_security_mode']}")

if __name__ == "__main__":
    # Install python-dotenv if needed
    try:
        import dotenv
    except ImportError:
        print("Installing python-dotenv...")
        os.system("pip install python-dotenv")
        import dotenv
    
    # Demo API key loading
    demo_api_key_integration()
    
    # Test enhanced system
    print("\n" + "="*80)
    enhanced_results = test_gemini_integration()
    
    print(f"\n🎉 GEMINI AI INTEGRATION TEST COMPLETE!")
    print("Enhanced FLYTBASE system now running with advanced AI analysis!")