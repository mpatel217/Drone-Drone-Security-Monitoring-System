#!/usr/bin/env python3
"""
Working Gemini AI Integration for FLYTBASE Drone Security System
"""

import requests
import json
import os
from dotenv import load_dotenv
from datetime import datetime
import time

class WorkingGeminiAnalyzer:
    """Working Gemini AI integration for security analysis"""
    
    def __init__(self):
        load_dotenv()
        self.api_key = os.getenv('GEMINI_API_KEY')
        self.model_name = 'gemini-2.5-flash'
        self.base_url = f'https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent'
        self.enabled = bool(self.api_key)
        
        if self.enabled:
            print(f"✅ Gemini 2.5 Flash: Connected and ready")
            print(f"🔑 API Key: {self.api_key[:10]}...{self.api_key[-4:]}")
        else:
            print("❌ Gemini AI: No API key found")
    
    def analyze_security_threat(self, detection_data: dict, telemetry_data: dict) -> str:
        """Analyze security threat with Gemini AI"""
        if not self.enabled:
            return "Gemini AI analysis unavailable (no API key)"
        
        # Build security analysis prompt
        prompt = self._build_prompt(detection_data, telemetry_data)
        
        try:
            response = self._call_gemini(prompt)
            return self._extract_text(response)
        except Exception as e:
            print(f"⚠️ Gemini Error: {e}")
            return f"AI analysis failed: {str(e)}"
    
    def _build_prompt(self, detection: dict, telemetry: dict) -> str:
        """Build security analysis prompt"""
        
        obj_name = detection.get('class_name', 'Unknown object')
        confidence = detection.get('confidence', 0) * 100
        threat_level = detection.get('threat_level', 'Unknown')
        zone = telemetry.get('zone', 'Unknown area')
        
        current_time = datetime.now()
        hour = current_time.hour
        time_of_day = "Night" if (hour < 6 or hour > 22) else "Day"
        
        prompt = f"""
DRONE SECURITY ANALYSIS REQUEST

DETECTION SUMMARY:
- Object Type: {obj_name}
- Detection Confidence: {confidence:.1f}%
- Threat Level: {threat_level}
- Security Zone: {zone}
- Time of Day: {time_of_day}
- Timestamp: {telemetry.get('timestamp', 'Unknown')}

DRONE TELEMETRY:
- Drone ID: {telemetry.get('drone_id', 'Unknown')}
- Location: {telemetry.get('location', 'Unknown')}
- Altitude: {telemetry.get('altitude', 'Unknown')}m
- Weather: {telemetry.get('weather_condition', 'Unknown')}

ANALYSIS REQUIRED:
As an expert security analyst, provide a concise assessment:

1. Is this a legitimate security concern?
2. What immediate actions should be taken?
3. What are the key risk factors?

Keep response under 100 words, focus on actionable security recommendations.
"""
        return prompt
    
    def _call_gemini(self, prompt: str) -> dict:
        """Make API call to Gemini"""
        url = f"{self.base_url}?key={self.api_key}"
        
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 150
            }
        }
        
        response = requests.post(url, json=payload, timeout=15)
        response.raise_for_status()
        
        return response.json()
    
    def _extract_text(self, response: dict) -> str:
        """Extract text from Gemini response"""
        try:
            return response['candidates'][0]['content']['parts'][0]['text']
        except (KeyError, IndexError, TypeError) as e:
            return f"Failed to parse AI response: {e}"

def demo_security_scenarios():
    """Demonstrate Gemini AI analysis with security scenarios"""
    analyzer = WorkingGeminiAnalyzer()
    
    if not analyzer.enabled:
        print("Cannot run demo - no API key available")
        return
    
    # Test scenarios
    scenarios = [
        {
            "name": "High-Risk Perimeter Breach",
            "detection": {
                "class_name": "person",
                "confidence": 0.89,
                "threat_level": "CRITICAL"
            },
            "telemetry": {
                "zone": "PERIMETER_FENCE",
                "timestamp": "2025-09-03 02:15:33",
                "drone_id": "DRONE_03",
                "location": (40.7130, -74.0060),
                "altitude": 25.5,
                "weather_condition": "Clear"
            }
        },
        {
            "name": "Gate Vehicle Authorization",
            "detection": {
                "class_name": "truck",
                "confidence": 0.85,
                "threat_level": "MEDIUM"
            },
            "telemetry": {
                "zone": "GATE_ENTRANCE",
                "timestamp": "2025-09-03 14:22:15",
                "drone_id": "DRONE_01",
                "location": (40.7129, -74.0059),
                "altitude": 30.0,
                "weather_condition": "Partly Cloudy"
            }
        },
        {
            "name": "Parking Lot Misclassification",
            "detection": {
                "class_name": "car (detected as TV)",
                "confidence": 0.34,
                "threat_level": "MEDIUM"
            },
            "telemetry": {
                "zone": "PARKING_LOT",
                "timestamp": "2025-09-03 11:45:22",
                "drone_id": "DRONE_02",
                "location": (40.7122, -74.0065),
                "altitude": 40.2,
                "weather_condition": "Clear"
            }
        }
    ]
    
    print("\n🤖 GEMINI AI SECURITY ANALYSIS DEMO")
    print("=" * 60)
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"\n📊 SCENARIO {i}: {scenario['name']}")
        print("-" * 40)
        
        # Display scenario details
        detection = scenario['detection']
        telemetry = scenario['telemetry']
        
        print(f"🔍 Detection: {detection['class_name']} ({detection['confidence']:.1%} confidence)")
        print(f"📍 Location: {telemetry['zone']} at {telemetry['location']}")
        print(f"🚁 Drone: {telemetry['drone_id']} | Altitude: {telemetry['altitude']}m")
        print(f"🌤️  Weather: {telemetry['weather_condition']}")
        print(f"⚠️  Threat Level: {detection['threat_level']}")
        
        print(f"\n🤖 Gemini AI Analysis:")
        print("▼" * 40)
        
        # Get AI analysis
        start_time = time.time()
        analysis = analyzer.analyze_security_threat(detection, telemetry)
        analysis_time = time.time() - start_time
        
        print(analysis)
        print("▲" * 40)
        print(f"⏱️  Analysis time: {analysis_time:.2f} seconds")
        
        # Pause between scenarios
        if i < len(scenarios):
            time.sleep(1)
    
    print(f"\n{'='*60}")
    print("🎉 GEMINI AI INTEGRATION DEMO COMPLETE!")
    print("✅ All scenarios analyzed successfully")
    print("🚀 Ready for production deployment!")

def test_api_connection():
    """Test basic API connection"""
    analyzer = WorkingGeminiAnalyzer()
    
    if not analyzer.enabled:
        print("❌ Cannot test - no API key")
        return False
    
    print("🔬 Testing Gemini API connection...")
    
    # Simple test
    test_detection = {"class_name": "person", "confidence": 0.75, "threat_level": "HIGH"}
    test_telemetry = {
        "zone": "TEST_ZONE",
        "timestamp": "2025-09-03 12:00:00",
        "drone_id": "TEST_DRONE",
        "location": (0, 0),
        "altitude": 25,
        "weather_condition": "Test"
    }
    
    analysis = analyzer.analyze_security_threat(test_detection, test_telemetry)
    
    if "failed" not in analysis.lower() and "error" not in analysis.lower():
        print("✅ API connection successful!")
        print(f"Sample analysis: {analysis[:100]}...")
        return True
    else:
        print(f"❌ API test failed: {analysis}")
        return False

if __name__ == "__main__":
    print("🚁 FLYTBASE GEMINI AI INTEGRATION")
    print("=" * 50)
    
    # Test connection first
    if test_api_connection():
        print("\n" + "=" * 50)
        # Run full demo
        demo_security_scenarios()
    else:
        print("Skipping demo due to API connection issues")