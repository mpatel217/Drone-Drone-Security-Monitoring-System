@echo off
echo 🚀 FLYTBASE Drone Security Agent - Quick Start
echo ===============================================

REM Change to project directory
cd /d "%~dp0"

echo 📁 Current Directory: %CD%

REM Check Python installation
echo 🐍 Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python not found! Please install Python 3.8+ first
    echo 💡 Download from: https://python.org/downloads/
    pause
    exit /b 1
)

python --version
echo ✅ Python found!

REM Install essential dependencies
echo 📦 Installing essential dependencies...
pip install pydantic python-dotenv --quiet

if %errorlevel% neq 0 (
    echo ⚠️  Using pip install --user as fallback...
    pip install --user pydantic python-dotenv --quiet
)

echo ✅ Dependencies installed!

REM Create necessary directories
echo 📁 Creating directories...
if not exist "data" mkdir data
if not exist "data\databases" mkdir data\databases
if not exist "data\models" mkdir data\models
if not exist "logs" mkdir logs
echo ✅ Directories created!

REM Initialize database (simplified)
echo 📊 Initializing database...
python -c "
import sqlite3
import json
from pathlib import Path

# Create database
db_path = Path('data/databases/drone.db')
db_path.parent.mkdir(parents=True, exist_ok=True)

with sqlite3.connect(db_path) as conn:
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS agents (
        agent_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        status TEXT DEFAULT 'active'
    )''')
    cursor.execute('''INSERT OR IGNORE INTO agents VALUES 
        ('security_agent', 'SecurityAlertAgent', 'ready'),
        ('indexing_agent', 'FrameIndexingAgent', 'ready'),
        ('qa_agent', 'QAAgent', 'ready'),
        ('orchestration_agent', 'OrchestrationAgent', 'ready')
    ''')
    conn.commit()

# Create FAISS mock file
with open('data/databases/frame_index.faiss', 'wb') as f:
    f.write(b'MOCK_FAISS_INDEX')

print('✅ Database initialized successfully!')
"

if %errorlevel% neq 0 (
    echo ❌ Database initialization failed
    pause
    exit /b 1
)

REM Run the system
echo 🚀 Starting Drone Security System...
python execute_system.py

if %errorlevel% neq 0 (
    echo ❌ System execution failed
    pause
    exit /b 1
)

echo 🎉 System execution completed!
echo 💡 Check the output above for system status
pause