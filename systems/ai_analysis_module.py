#!/usr/bin/env python3
"""
AI Analysis Module for FLYTBASE Drone Security System
Integrates with Gemini API for advanced threat analysis
"""

import requests
import json
import time
from typing import Dict, Optional, List
from datetime import datetime
import os

class GeminiAIAnalyzer:
    """Advanced AI analysis using Google Gemini API"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get('GEMINI_API_KEY')
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent"
        self.enabled = bool(self.api_key)
        
        if self.enabled:
            print("✅ Gemini AI: Connected and ready for advanced analysis")
        else:
            print("⚠️ Gemini AI: Disabled (no API key provided)")
    
    def analyze_security_threat(self, detection: Dict, telemetry: Dict, context: Dict = None) -> str:
        """Analyze security threat with advanced AI reasoning"""
        if not self.enabled:
            return self._fallback_analysis(detection, telemetry)
        
        # Construct detailed prompt for Gemini
        prompt = self._build_security_prompt(detection, telemetry, context)
        
        try:
            response = self._call_gemini_api(prompt)
            return self._parse_gemini_response(response)
        except Exception as e:
            print(f"⚠️ Gemini API Error: {e}")
            return self._fallback_analysis(detection, telemetry)
    
    def _build_security_prompt(self, detection: Dict, telemetry: Dict, context: Dict = None) -> str:
        """Build comprehensive security analysis prompt"""
        
        current_time = datetime.now().strftime("%H:%M")
        is_night = "22:00" <= current_time or current_time <= "06:00"
        
        prompt = f"""
You are an expert security analyst for a drone surveillance system. Analyze this security detection and provide a comprehensive threat assessment.

DETECTION DATA:
- Object: {detection.get('class_name', 'Unknown')}
- Confidence: {detection.get('confidence', 0):.2%}
- Location: Zone {telemetry.get('zone', 'Unknown')}
- Coordinates: ({telemetry.get('location', (0,0))[0]:.4f}, {telemetry.get('location', (0,0))[1]:.4f})
- Time: {telemetry.get('timestamp', 'Unknown')} ({'Night' if is_night else 'Day'}time)
- Drone ID: {telemetry.get('drone_id', 'Unknown')}
- Weather: {telemetry.get('weather_condition', 'Unknown')}

CONTEXTUAL FACTORS:
- Current threat level: {detection.get('threat_level', 'Unknown')}
- Zone type: {telemetry.get('zone', 'Unknown')}
- Detection quality: {detection.get('type', 'Unknown')}
- Object area: {detection.get('area', 0):.0f} pixels²

ANALYSIS REQUIRED:
1. Threat Level Assessment (Critical/High/Medium/Low)
2. Behavioral Analysis - What does this detection suggest?
3. Risk Factors - What makes this concerning or routine?
4. Recommended Actions - Specific security response steps
5. False Positive Probability - How likely is this a false alarm?

Provide a concise but comprehensive analysis in 2-3 sentences focusing on actionable security insights.
"""
        return prompt
    
    def _call_gemini_api(self, prompt: str) -> Dict:
        """Make API call to Gemini"""
        headers = {
            'Content-Type': 'application/json',
        }
        
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0.3,  # Lower for more consistent security analysis
                "topK": 40,
                "topP": 0.95,
                "maxOutputTokens": 200,  # Concise responses
            }
        }
        
        url = f"{self.base_url}?key={self.api_key}"
        
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        
        return response.json()
    
    def _parse_gemini_response(self, response: Dict) -> str:
        """Extract analysis text from Gemini response"""
        try:
            candidates = response.get('candidates', [])
            if candidates:
                content = candidates[0].get('content', {})
                parts = content.get('parts', [])
                if parts:
                    return parts[0].get('text', 'Analysis unavailable')
        except Exception as e:
            print(f"Error parsing Gemini response: {e}")
        
        return "AI analysis parsing failed"
    
    def _fallback_analysis(self, detection: Dict, telemetry: Dict) -> str:
        """Provide rule-based analysis when Gemini is unavailable"""
        
        obj_type = detection.get('class_name', 'unknown')
        confidence = detection.get('confidence', 0)
        zone = telemetry.get('zone', 'UNKNOWN')
        threat_level = detection.get('threat_level', 'LOW')
        
        current_hour = datetime.now().hour
        is_night = 22 <= current_hour or current_hour <= 6
        
        # Rule-based analysis templates
        if threat_level == 'CRITICAL':
            return f"CRITICAL SECURITY ALERT: {obj_type.title()} detected in {zone} with {confidence:.1%} confidence during {'night hours' if is_night else 'day'}. Immediate security response required. High probability of unauthorized access attempt."
        
        elif threat_level == 'HIGH':
            return f"HIGH PRIORITY: {obj_type.title()} identification in restricted {zone} zone. {confidence:.1%} detection confidence suggests legitimate security concern. Recommend immediate verification and potential security team dispatch."
        
        elif threat_level == 'MEDIUM':
            return f"MEDIUM THREAT: {obj_type.title()} detected in {zone} area. Detection confidence {confidence:.1%} indicates possible security event. Monitor closely and prepare response protocols if behavior escalates."
        
        else:
            return f"LOW PRIORITY: Routine {obj_type} detection in {zone} monitoring area. {confidence:.1%} confidence suggests normal activity pattern. Continue standard surveillance protocol."
    
    def batch_analyze_scenario(self, scenario_results: Dict) -> Dict:
        """Analyze entire scenario with AI insights"""
        if not self.enabled:
            return {"analysis": "Gemini AI analysis unavailable", "insights": []}
        
        scenario_info = scenario_results.get('scenario_info', {})
        frames = scenario_results.get('frames_processed', [])
        
        # Build scenario summary prompt
        prompt = f"""
Analyze this drone security scenario for patterns and overall threat assessment:

SCENARIO: {scenario_info.get('name', 'Unknown')}
DESCRIPTION: {scenario_info.get('description', 'Unknown')}
TOTAL ALERTS: {scenario_results.get('total_alerts', 0)}
FRAMES ANALYZED: {len(frames)}

ALERT BREAKDOWN:
"""
        
        for threat_level, count in scenario_results.get('threat_summary', {}).items():
            if count > 0:
                prompt += f"- {threat_level}: {count} alerts\n"
        
        prompt += """
Provide:
1. Overall security assessment of this scenario
2. Pattern analysis - what does the sequence suggest?
3. Key security insights and recommendations
4. False positive assessment

Keep response under 150 words, focus on actionable security intelligence.
"""
        
        try:
            response = self._call_gemini_api(prompt)
            analysis = self._parse_gemini_response(response)
            
            return {
                "scenario_analysis": analysis,
                "ai_confidence": "High",
                "analysis_timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "scenario_analysis": f"Advanced AI analysis failed: {e}",
                "ai_confidence": "Low", 
                "analysis_timestamp": datetime.now().isoformat()
            }

class OpenAIAnalyzer:
    """Alternative AI analyzer using OpenAI API (as backup)"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get('OPENAI_API_KEY')
        self.enabled = bool(self.api_key)
        
        if self.enabled:
            print("✅ OpenAI: Connected as backup AI analyzer")
        else:
            print("ℹ️ OpenAI: Not configured (optional backup)")
    
    def analyze_security_threat(self, detection: Dict, telemetry: Dict) -> str:
        """Basic OpenAI analysis (implement if needed)"""
        if not self.enabled:
            return "OpenAI analysis not available"
        
        # Implementation would go here
        return "OpenAI analysis would be implemented here"

def get_ai_analyzer(preferred: str = "gemini") -> 'GeminiAIAnalyzer':
    """Factory function to get appropriate AI analyzer"""
    if preferred.lower() == "gemini":
        return GeminiAIAnalyzer()
    elif preferred.lower() == "openai":
        return OpenAIAnalyzer()
    else:
        return GeminiAIAnalyzer()  # Default to Gemini

def demo_ai_analysis():
    """Demonstrate AI analysis capabilities"""
    print("🤖 AI ANALYSIS MODULE DEMO")
    print("=" * 50)
    
    analyzer = GeminiAIAnalyzer()
    
    # Sample detection data
    sample_detection = {
        'class_name': 'person',
        'confidence': 0.87,
        'threat_level': 'HIGH',
        'area': 15000,
        'type': 'confirmed'
    }
    
    sample_telemetry = {
        'zone': 'SECURE_BUILDING',
        'location': (40.7132, -74.0052),
        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'drone_id': 'DRONE_01',
        'weather_condition': 'Clear'
    }
    
    print("Sample Analysis:")
    analysis = analyzer.analyze_security_threat(sample_detection, sample_telemetry)
    print(f"AI Analysis: {analysis}")

if __name__ == "__main__":
    demo_ai_analysis()