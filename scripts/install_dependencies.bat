@echo off
echo 🚀 INSTALLING DRONE SECURITY AGENT DEPENDENCIES
echo ================================================

echo 📦 Upgrading pip first...
python -m pip install --upgrade pip

echo 📦 Installing core AI/ML dependencies...
python -m pip install langchain>=0.2.0
python -m pip install langchain-huggingface>=0.0.3
python -m pip install transformers>=4.36.0
python -m pip install torch>=2.1.0
python -m pip install torchvision>=0.16.0
python -m pip install accelerate>=0.24.0

echo 📦 Installing computer vision dependencies...
python -m pip install opencv-python>=4.10.0
python -m pip install ultralytics>=8.2.0
python -m pip install Pillow>=10.0.0

echo 📦 Installing vector search and embeddings...
python -m pip install faiss-cpu>=1.8.0
python -m pip install sentence-transformers>=2.2.2
python -m pip install clip-by-openai>=1.0

echo 📦 Installing data processing libraries...
python -m pip install pandas>=2.2.0
python -m pip install numpy>=1.26.0
python -m pip install scikit-learn>=1.3.0
python -m pip install matplotlib>=3.8.0
python -m pip install seaborn>=0.13.0

echo 📦 Installing database and storage...
python -m pip install sqlalchemy>=2.0.0
python -m pip install databases>=0.8.0

echo 📦 Installing API and web framework...
python -m pip install fastapi>=0.104.0
python -m pip install uvicorn>=0.24.0
python -m pip install websockets>=12.0
python -m pip install python-multipart>=0.0.6

echo 📦 Installing configuration and environment...
python -m pip install python-dotenv>=1.0.0
python -m pip install pydantic>=2.5.0
python -m pip install pydantic-settings>=2.1.0
python -m pip install python-json-logger>=2.0.0

echo 📦 Installing testing framework...
python -m pip install pytest>=8.0.0
python -m pip install pytest-mock>=3.12.0
python -m pip install pytest-asyncio>=0.23.0
python -m pip install pytest-cov>=4.1.0
python -m pip install pytest-benchmark>=4.0.0

echo 📦 Installing code quality tools...
python -m pip install black>=24.0.0
python -m pip install flake8>=7.0.0
python -m pip install isort>=5.13.0
python -m pip install mypy>=1.8.0

echo 📦 Installing utilities and helpers...
python -m pip install tqdm>=4.66.0
python -m pip install click>=8.1.0
python -m pip install rich>=13.7.0
python -m pip install loguru>=0.7.0

echo 📦 Installing HTTP and networking...
python -m pip install httpx>=0.25.0
python -m pip install requests>=2.31.0
python -m pip install aiohttp>=3.9.0

echo 📦 Installing async and file handling...
python -m pip install aiofiles>=23.2.1
python -m pip install python-dateutil>=2.8.2
python -m pip install pytz>=2024.1
python -m pip install glob2>=0.7

echo 📦 Installing security libraries...
python -m pip install cryptography>=41.0.0
python -m pip install bcrypt>=4.1.0
python -m pip install passlib>=1.7.4

echo ✅ INSTALLATION COMPLETE!
echo ================================
echo 🎯 All dependencies have been installed successfully!
echo 📊 You can now run the drone security system.
echo 🚀 Next: Run 'python process_video_here.py' to test video processing
echo.
pause