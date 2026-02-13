# FLYTBASE Integration Demos

This directory contains demonstration scripts that showcase different aspects of the FLYTBASE Drone Security System.

## Available Demos

### 1. Basic Detection Demo (`demo_basic_detection.py`)
- **Purpose**: Demonstrates core YOLO object detection capabilities
- **Features**: 
  - Calibrated detection thresholds
  - Object classification
  - Real-time processing metrics
- **Usage**: `python demo_basic_detection.py`

### 2. Motion Tracking Demo (`demo_motion_tracking.py`)
- **Purpose**: Showcases motion detection and behavioral analysis
- **Features**:
  - Background subtraction (MOG2)
  - Motion blob detection
  - Threat level assessment
  - Frame-by-frame analysis
- **Usage**: `python demo_motion_tracking.py`

### 3. AI Integration Demo (`demo_ai_integration.py`)
- **Purpose**: Demonstrates the complete AI pipeline
- **Features**:
  - Multi-modal AI analysis (YOLO + VLM + CLIP)
  - Contextual scene understanding
  - Semantic frame indexing
  - Security alert generation
- **Usage**: `python demo_ai_integration.py`

## Running the Demos

From the FLYTBASE root directory:

```bash
# Basic detection
python examples/integration_demos/demo_basic_detection.py

# Motion tracking
python examples/integration_demos/demo_motion_tracking.py

# Full AI integration
python examples/integration_demos/demo_ai_integration.py
```

## Requirements

All demos require:
- Python 3.8+
- Dependencies from requirements.txt
- Video files in the videos/ directory

## Demo Outputs

Each demo will generate:
- Real-time processing logs
- Detection results with confidence scores
- Performance metrics (FPS, accuracy)
- JSON result files for further analysis

## Troubleshooting

If you encounter import errors:
1. Ensure you're running from the FLYTBASE root directory
2. Install all requirements: `pip install -r requirements.txt`
3. Check that video files exist in the videos/ directory

For additional help, see the main README.md file.