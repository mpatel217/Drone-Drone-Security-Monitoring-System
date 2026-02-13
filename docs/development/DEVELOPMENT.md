# Development Guide

## 🛠️ Development Setup

### Local Development Environment

1. **Clone Repository**
```bash
git clone <repository-url>
cd drone-security-agent
```

2. **Python Environment Setup**
```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Upgrade pip
python -m pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
```

3. **Environment Configuration**
```bash
# Copy environment template
cp .env.example .env

# Edit configuration
# Set model paths, database locations, API keys, etc.
```

4. **Initialize Database**
```bash
# Create database schema
python scripts/init_database.py

# Run migrations if any
python scripts/migrate_database.py
```

5. **Download AI Models** (Optional for full functionality)
```bash
# Download pre-trained models
python scripts/download_models.py

# Or use automatic download on first run
export DOWNLOAD_MODELS_ON_STARTUP=true
```

### Development Workflow

#### Code Style & Formatting
```bash
# Format code
black src/ tests/
isort src/ tests/

# Lint code
flake8 src/ tests/
mypy src/

# All-in-one formatting
make format
```

#### Testing
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src

# Run specific test categories
pytest -m unit
pytest -m integration
pytest -m "not slow"

# Run specific test file
pytest tests/test_frame_processor.py -v
```

#### Documentation
```bash
# Generate API documentation
sphinx-build -b html docs/ docs/_build/

# Serve documentation locally
cd docs/_build && python -m http.server 8000
```

## 🏗️ Project Structure Deep Dive

```
drone-security-agent/
├── src/                         # Source code
│   ├── __init__.py
│   ├── main.py                  # Application entry point
│   ├── config/                  # Configuration management
│   │   ├── __init__.py
│   │   ├── settings.py          # Pydantic settings
│   │   └── constants.py         # Global constants
│   ├── agent/                   # LangChain agent components
│   │   ├── __init__.py
│   │   ├── security_agent.py    # Main security alert agent
│   │   ├── indexing_agent.py    # Frame indexing agent
│   │   ├── tools.py            # Custom LangChain tools
│   │   └── prompts.py          # Prompt templates
│   ├── detection/              # Object detection components
│   │   ├── __init__.py
│   │   ├── yolo_detector.py    # YOLOv10 integration
│   │   ├── vlm_analyzer.py     # VLM (Qwen2.5-VL) integration
│   │   └── mock_detector.py    # Mock detection for simulation
│   ├── indexing/               # Frame indexing system
│   │   ├── __init__.py
│   │   ├── frame_indexer.py    # FAISS vector store integration
│   │   ├── database.py         # SQLite database manager
│   │   └── search_engine.py    # Semantic search implementation
│   ├── processing/             # Data processing pipeline
│   │   ├── __init__.py
│   │   ├── frame_processor.py  # Main frame processing logic
│   │   ├── telemetry_parser.py # Telemetry data processing
│   │   └── batch_processor.py  # Batch processing utilities
│   ├── simulation/             # Data simulation components
│   │   ├── __init__.py
│   │   ├── frame_simulator.py  # Mock frame generation
│   │   ├── telemetry_simulator.py # Mock telemetry generation
│   │   └── visdrone_data.py    # VisDrone dataset simulation
│   └── utils/                  # Utility functions
│       ├── __init__.py
│       ├── logging_config.py   # Logging setup
│       ├── exceptions.py       # Custom exceptions
│       ├── validators.py       # Data validation functions
│       └── helpers.py          # General helper functions
├── tests/                      # Test suite
│   ├── __init__.py
│   ├── conftest.py            # Pytest configuration
│   ├── fixtures/              # Test fixtures and mock data
│   ├── unit/                  # Unit tests
│   ├── integration/           # Integration tests
│   └── performance/           # Performance tests
├── data/                      # Data storage
│   ├── raw/                   # Raw input data
│   ├── processed/             # Processed data
│   ├── models/                # Downloaded AI models
│   └── databases/             # SQLite databases
├── reports/                   # Generated reports and outputs
│   ├── test_coverage/         # Coverage reports
│   ├── performance/           # Performance benchmarks
│   └── analysis/              # Security analysis reports
├── scripts/                   # Utility scripts
│   ├── init_database.py       # Database initialization
│   ├── download_models.py     # Model download script
│   ├── run_simulation.py      # Simulation runner
│   └── benchmark.py           # Performance benchmarking
├── docker/                    # Docker configuration
│   ├── Dockerfile             # Main Docker image
│   ├── docker-compose.yml     # Multi-container setup
│   └── docker-compose.dev.yml # Development setup
└── docs/                      # Documentation (already created)
```

## 🔧 Configuration Management

### Environment Variables
```bash
# .env file structure
# Application Settings
DEBUG=true
LOG_LEVEL=INFO
APP_NAME="Drone Security Agent"

# Database Configuration
SQLITE_DB_PATH=data/databases/drone.db
FAISS_INDEX_PATH=data/databases/frame_index.faiss

# AI Model Configuration
YOLO_MODEL_PATH=data/models/yolov10n.pt
VLM_MODEL_NAME=Qwen/Qwen2.5-VL-7B-Instruct
EMBEDDING_MODEL_NAME=openai/clip-vit-base-patch32
USE_GPU=false

# Processing Configuration
MAX_FRAMES_PER_BATCH=10
PROCESSING_TIMEOUT=30
ALERT_THRESHOLD=0.7

# Simulation Configuration
SIMULATION_MODE=true
FRAME_COUNT=20
SIMULATION_SPEED=1.0

# API Configuration (for future features)
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=1

# Security Configuration
SECRET_KEY=your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1

# External Services (optional)
OPENAI_API_KEY=your-openai-key  # If using OpenAI models
HUGGINGFACE_TOKEN=your-hf-token  # If using private HF models
```

### Settings Management
```python
# src/config/settings.py
from pydantic_settings import BaseSettings
from pydantic import Field
from pathlib import Path
from typing import Optional

class DroneSettings(BaseSettings):
    # Application Settings
    debug: bool = Field(default=False, env="DEBUG")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    app_name: str = Field(default="Drone Security Agent", env="APP_NAME")
    
    # Database Settings
    sqlite_db_path: Path = Field(default=Path("data/databases/drone.db"), env="SQLITE_DB_PATH")
    faiss_index_path: Path = Field(default=Path("data/databases/frame_index.faiss"), env="FAISS_INDEX_PATH")
    
    # AI Model Settings
    yolo_model_path: Path = Field(default=Path("data/models/yolov10n.pt"), env="YOLO_MODEL_PATH")
    vlm_model_name: str = Field(default="Qwen/Qwen2.5-VL-7B-Instruct", env="VLM_MODEL_NAME")
    embedding_model_name: str = Field(default="openai/clip-vit-base-patch32", env="EMBEDDING_MODEL_NAME")
    use_gpu: bool = Field(default=False, env="USE_GPU")
    
    # Processing Settings
    max_frames_per_batch: int = Field(default=10, env="MAX_FRAMES_PER_BATCH")
    processing_timeout: int = Field(default=30, env="PROCESSING_TIMEOUT")
    alert_threshold: float = Field(default=0.7, env="ALERT_THRESHOLD")
    
    # Simulation Settings
    simulation_mode: bool = Field(default=True, env="SIMULATION_MODE")
    frame_count: int = Field(default=20, env="FRAME_COUNT")
    simulation_speed: float = Field(default=1.0, env="SIMULATION_SPEED")
    
    # Optional API Keys
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    huggingface_token: Optional[str] = Field(default=None, env="HUGGINGFACE_TOKEN")
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        
    def ensure_directories(self):
        """Create necessary directories if they don't exist"""
        for path_field in [self.sqlite_db_path, self.faiss_index_path, self.yolo_model_path]:
            path_field.parent.mkdir(parents=True, exist_ok=True)

# Global settings instance
settings = DroneSettings()
```

## 🧪 Testing Strategy

### Test Categories
- **Unit Tests** (`tests/unit/`): Test individual functions and classes
- **Integration Tests** (`tests/integration/`): Test component interactions
- **Performance Tests** (`tests/performance/`): Benchmark processing speed
- **End-to-End Tests** (`tests/e2e/`): Test complete workflows

### Running Tests
```bash
# Quick test run (unit tests only)
make test-quick

# Full test suite
make test-full

# With coverage report
make test-coverage

# Performance benchmarks
make test-performance

# Continuous testing during development
make test-watch
```

### Test Configuration
```python
# tests/conftest.py
import pytest
import tempfile
import shutil
from pathlib import Path
from src.config.settings import DroneSettings

@pytest.fixture
def temp_settings():
    """Create temporary settings for testing"""
    temp_dir = tempfile.mkdtemp()
    settings = DroneSettings(
        sqlite_db_path=Path(temp_dir) / "test_drone.db",
        faiss_index_path=Path(temp_dir) / "test_index.faiss",
        simulation_mode=True,
        debug=True
    )
    settings.ensure_directories()
    yield settings
    shutil.rmtree(temp_dir)

@pytest.fixture
def mock_frame_data():
    """Standard mock frame data for testing"""
    return {
        "frame_id": 1,
        "timestamp": "2025-01-01T23:01:00Z",
        "description": "Blue truck at main gate",
        "location": {
            "zone": "Gate",
            "lat": 37.7749,
            "lon": -122.4194
        },
        "detections": [
            {"class": "truck", "confidence": 0.95, "bbox": [100, 100, 200, 200]}
        ]
    }
```

## 📊 Logging & Monitoring

### Logging Configuration
```python
# src/utils/logging_config.py
import logging
import sys
from pathlib import Path
from loguru import logger
from rich.logging import RichHandler

def setup_logging(log_level: str = "INFO", log_file: str = "drone_agent.log"):
    """Configure logging for the application"""
    
    # Remove default loguru handler
    logger.remove()
    
    # Console handler with rich formatting
    logger.add(
        RichHandler(console=sys.stdout, show_time=True, show_path=True),
        level=log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
        colorize=True
    )
    
    # File handler for persistent logging
    log_path = Path("logs") / log_file
    log_path.parent.mkdir(exist_ok=True)
    
    logger.add(
        str(log_path),
        level=log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
        rotation="10 MB",
        retention="1 week",
        compression="zip"
    )
    
    # Configure standard library logging to use loguru
    class InterceptHandler(logging.Handler):
        def emit(self, record):
            logger_opt = logger.opt(depth=6, exception=record.exc_info)
            logger_opt.log(record.levelname, record.getMessage())
    
    logging.basicConfig(handlers=[InterceptHandler()], level=0)
    
    return logger
```

### Performance Monitoring
```python
# src/utils/performance_monitor.py
import time
import functools
import psutil
from typing import Dict, Any
from loguru import logger

class PerformanceMonitor:
    def __init__(self):
        self.metrics = {}
    
    def time_function(self, func_name: str = None):
        """Decorator to time function execution"""
        def decorator(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    execution_time = time.time() - start_time
                    
                    name = func_name or f"{func.__module__}.{func.__name__}"
                    self.record_metric(name, {"execution_time": execution_time, "status": "success"})
                    
                    logger.info(f"{name} completed in {execution_time:.3f}s")
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    name = func_name or f"{func.__module__}.{func.__name__}"
                    self.record_metric(name, {"execution_time": execution_time, "status": "error", "error": str(e)})
                    logger.error(f"{name} failed after {execution_time:.3f}s: {e}")
                    raise
            return wrapper
        return decorator
    
    def record_metric(self, metric_name: str, data: Dict[str, Any]):
        """Record a performance metric"""
        if metric_name not in self.metrics:
            self.metrics[metric_name] = []
        
        data["timestamp"] = time.time()
        data["memory_usage"] = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        
        self.metrics[metric_name].append(data)
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get summary of all collected metrics"""
        summary = {}
        for metric_name, data_points in self.metrics.items():
            if data_points:
                execution_times = [dp["execution_time"] for dp in data_points if "execution_time" in dp]
                summary[metric_name] = {
                    "count": len(data_points),
                    "avg_execution_time": sum(execution_times) / len(execution_times) if execution_times else 0,
                    "max_execution_time": max(execution_times) if execution_times else 0,
                    "min_execution_time": min(execution_times) if execution_times else 0,
                    "success_rate": len([dp for dp in data_points if dp.get("status") == "success"]) / len(data_points)
                }
        return summary

# Global performance monitor instance
performance_monitor = PerformanceMonitor()
```

## 🚀 Deployment

### Docker Deployment
```dockerfile
# Dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ src/
COPY data/ data/
COPY scripts/ scripts/

# Create non-root user
RUN useradd --create-home --shell /bin/bash drone_user
RUN chown -R drone_user:drone_user /app
USER drone_user

# Initialize database
RUN python scripts/init_database.py

EXPOSE 8000

CMD ["python", "-m", "src.main"]
```

### Docker Compose
```yaml
# docker-compose.yml
version: '3.8'

services:
  drone-agent:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    environment:
      - DEBUG=false
      - LOG_LEVEL=INFO
      - USE_GPU=false
    restart: unless-stopped
    
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    restart: unless-stopped
    
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    restart: unless-stopped
```

## 🛡️ Security Guidelines

### Code Security
- Never commit secrets or API keys to version control
- Use environment variables for sensitive configuration
- Validate all input data to prevent injection attacks
- Use type hints and validation (Pydantic) for data integrity
- Regular dependency updates and security scanning

### Data Security
- Encrypt sensitive data at rest and in transit
- Implement proper access controls for database and files
- Log security events for audit purposes
- Regular backups with encryption
- Comply with relevant privacy regulations (GDPR, CCPA)

## 📝 Contributing Guidelines

### Code Standards
- Follow PEP 8 style guide
- Use type hints for all functions and methods
- Write docstrings for all public functions
- Maintain test coverage above 80%
- Use meaningful variable and function names

### Pull Request Process
1. Create feature branch from `main`
2. Make changes with appropriate tests
3. Ensure all tests pass and code is formatted
4. Update documentation if needed
5. Create pull request with detailed description
6. Address review feedback
7. Squash commits before merge

### Commit Message Format
```
<type>(<scope>): <subject>

<body>

<footer>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

Example:
```
feat(agent): add adaptive alert threshold learning

Implement machine learning component that adjusts alert 
thresholds based on historical false positive rates.

Closes #123
```

---

*This development guide provides comprehensive information for contributing to and extending the Drone Security Analyst Agent project.*