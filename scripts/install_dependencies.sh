#!/bin/bash
echo "🚀 INSTALLING DRONE SECURITY AGENT DEPENDENCIES"
echo "================================================"

echo "📦 Upgrading pip first..."
python -m pip install --upgrade pip

echo "📦 Installing all dependencies from requirements.txt..."
python -m pip install -r requirements.txt

echo "✅ INSTALLATION COMPLETE!"
echo "================================"
echo "🎯 All dependencies have been installed successfully!"
echo "📊 You can now run the drone security system."
echo "🚀 Next: Run 'python process_video_here.py' to test video processing"