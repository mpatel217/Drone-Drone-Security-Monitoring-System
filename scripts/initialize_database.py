"""
Database Initialization Script

This script initializes all required databases and creates the necessary
directory structure for the Drone Security Agent system.
"""

import sys
import sqlite3
from pathlib import Path
from datetime import datetime
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from utils.logger import setup_logger
from config.config import get_config

logger = setup_logger(__name__)


class DatabaseInitializer:
    """Handles database initialization and setup."""
    
    def __init__(self):
        self.config = get_config()
        self.db_path = self.config.database.path
        self.faiss_path = Path("data/databases/frame_index.faiss")
        
    def initialize_all(self):
        """Initialize all databases and directory structure."""
        print("📊 FLYTBASE Database Initialization")
        print("=" * 40)
        
        try:
            # Create directory structure
            self._create_directories()
            
            # Initialize SQLite database
            self._initialize_sqlite()
            
            # Initialize FAISS index (mock)
            self._initialize_faiss()
            
            # Verify setup
            self._verify_setup()
            
            print("\n✅ Database initialization completed successfully!")
            return True
            
        except Exception as e:
            print(f"\n❌ Database initialization failed: {e}")
            logger.error(f"Database initialization failed: {e}")
            return False
    
    def _create_directories(self):
        """Create all required directories."""
        print("\n📁 Creating directory structure...")
        
        directories = [
            "data",
            "data/databases",
            "data/models", 
            "data/models/yolo",
            "data/models/vlm",
            "data/models/clip",
            "data/cache",
            "data/raw",
            "data/processed",
            "data/frames",
            "logs",
            "temp"
        ]
        
        for directory in directories:
            dir_path = Path(directory)
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"   ✅ Created: {directory}")
        
        print("   📁 Directory structure created")
    
    def _initialize_sqlite(self):
        """Initialize SQLite database with all required tables."""
        print("\n🗄️  Initializing SQLite database...")
        
        # Ensure parent directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Connect and create tables
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create all required tables
            self._create_core_tables(cursor)
            
            # Create indexes for performance
            self._create_indexes(cursor)
            
            # Insert some initial data
            self._insert_initial_data(cursor)
            
            conn.commit()
        
        print(f"   ✅ SQLite database created: {self.db_path}")
    
    def _create_core_tables(self, cursor):
        """Create all core database tables."""
        cursor.executescript("""
            -- Telemetry tables
            CREATE TABLE IF NOT EXISTS telemetry_points (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                drone_id TEXT NOT NULL,
                timestamp REAL NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                altitude REAL NOT NULL,
                battery_level REAL,
                camera_angle REAL,
                weather_conditions TEXT,
                flight_mode TEXT,
                created_at REAL DEFAULT (julianday('now'))
            );
            
            -- Frame tables
            CREATE TABLE IF NOT EXISTS surveillance_frames (
                frame_id TEXT PRIMARY KEY,
                timestamp REAL NOT NULL,
                file_path TEXT,
                drone_id TEXT NOT NULL,
                lat REAL,
                lon REAL,
                altitude REAL,
                processing_status TEXT DEFAULT 'pending',
                created_at REAL DEFAULT (julianday('now'))
            );
            
            -- Detection tables
            CREATE TABLE IF NOT EXISTS detections (
                detection_id TEXT PRIMARY KEY,
                frame_id TEXT NOT NULL,
                class_name TEXT NOT NULL,
                confidence REAL NOT NULL,
                bbox_x INTEGER NOT NULL,
                bbox_y INTEGER NOT NULL,
                bbox_width INTEGER NOT NULL,
                bbox_height INTEGER NOT NULL,
                metadata TEXT,
                created_at REAL DEFAULT (julianday('now'))
            );
            
            -- Alert tables
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id TEXT PRIMARY KEY,
                frame_id TEXT,
                alert_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                evidence TEXT,
                confidence REAL,
                status TEXT DEFAULT 'active',
                created_at REAL DEFAULT (julianday('now'))
            );
            
            -- Agent tables
            CREATE TABLE IF NOT EXISTS agents (
                agent_id TEXT PRIMARY KEY,
                agent_type TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'active',
                created_at REAL DEFAULT (julianday('now'))
            );
            
            -- Memory tables for LangChain agents
            CREATE TABLE IF NOT EXISTS agent_memories (
                id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                importance INTEGER NOT NULL,
                timestamp REAL NOT NULL,
                last_accessed REAL,
                access_count INTEGER DEFAULT 0,
                tags TEXT,
                expires_at REAL,
                metadata TEXT
            );
            
            CREATE TABLE IF NOT EXISTS conversation_contexts (
                conversation_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                user_id TEXT,
                started_at REAL NOT NULL,
                last_activity REAL NOT NULL,
                turn_count INTEGER DEFAULT 0,
                context_summary TEXT,
                metadata TEXT
            );
        """)
    
    def _create_indexes(self, cursor):
        """Create database indexes for performance."""
        cursor.executescript("""
            CREATE INDEX IF NOT EXISTS idx_telemetry_drone_timestamp 
            ON telemetry_points (drone_id, timestamp);
            
            CREATE INDEX IF NOT EXISTS idx_frames_timestamp 
            ON surveillance_frames (timestamp);
            
            CREATE INDEX IF NOT EXISTS idx_detections_frame 
            ON detections (frame_id);
            
            CREATE INDEX IF NOT EXISTS idx_alerts_timestamp 
            ON alerts (created_at);
            
            CREATE INDEX IF NOT EXISTS idx_memories_agent_type 
            ON agent_memories (agent_id, memory_type);
        """)
    
    def _insert_initial_data(self, cursor):
        """Insert initial configuration data."""
        # Register system agents
        agents_data = [
            ('security_agent', 'security', 'SecurityAlertAgent', 'Autonomous security threat analysis'),
            ('indexing_agent', 'indexing', 'FrameIndexingAgent', 'Frame indexing and search'),
            ('qa_agent', 'qa', 'QAAgent', 'Question answering and reporting'),
            ('orchestration_agent', 'orchestration', 'OrchestrationAgent', 'Multi-agent coordination')
        ]
        
        for agent_id, agent_type, name, description in agents_data:
            cursor.execute("""
                INSERT OR IGNORE INTO agents (agent_id, agent_type, name, description)
                VALUES (?, ?, ?, ?)
            """, (agent_id, agent_type, name, description))
    
    def _initialize_faiss(self):
        """Initialize FAISS vector index (mock)."""
        print("\n🔍 Initializing FAISS vector index...")
        
        # Create mock FAISS index for development
        self.faiss_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create mock index file
        with open(self.faiss_path, 'wb') as f:
            f.write(b'MOCK_FAISS_INDEX')
        
        print(f"   ✅ FAISS index initialized: {self.faiss_path}")
    
    def _verify_setup(self):
        """Verify database setup is correct."""
        print("\n🔍 Verifying database setup...")
        
        # Check SQLite
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Check tables exist
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            # Check agents registered
            cursor.execute("SELECT COUNT(*) FROM agents")
            agent_count = cursor.fetchone()[0]
            
            print(f"   ✅ SQLite: {len(tables)} tables, {agent_count} agents")
        
        # Check FAISS
        if self.faiss_path.exists():
            print(f"   ✅ FAISS: Index initialized")
        
        print("   🎉 Verification completed successfully!")


def main():
    """Main initialization function.""" 
    try:
        initializer = DatabaseInitializer()
        success = initializer.initialize_all()
        
        if success:
            print("\n🎉 SUCCESS: Database ready!")
            print("\n💡 Next steps:")
            print("   • Run demo: python scripts/run_system.py")
            print("   • Test: python demo_agents.py")
        
        return 0 if success else 1
        
    except Exception as e:
        print(f"\n💥 ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())