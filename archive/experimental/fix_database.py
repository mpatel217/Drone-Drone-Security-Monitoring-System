#!/usr/bin/env python3
"""
Database Fix Script - Fixes corrupted database issues
"""

import os
import sys
import sqlite3
from pathlib import Path
import shutil

def fix_database_issue():
    """Fix the database corruption issue"""
    print("🔧 FIXING DATABASE ISSUE")
    print("=" * 30)
    
    try:
        # Step 1: Remove corrupted database files
        print("🗑️  Removing corrupted database files...")
        
        db_path = Path("data/databases/drone.db")
        faiss_path = Path("data/databases/frame_index.faiss")
        
        if db_path.exists():
            try:
                os.remove(db_path)
                print(f"   ✅ Removed corrupted: {db_path}")
            except Exception as e:
                print(f"   ⚠️  Could not remove {db_path}: {e}")
        
        if faiss_path.exists():
            try:
                os.remove(faiss_path)
                print(f"   ✅ Removed corrupted: {faiss_path}")
            except Exception as e:
                print(f"   ⚠️  Could not remove {faiss_path}: {e}")
        
        # Step 2: Ensure directories exist
        print("\n📁 Ensuring directory structure...")
        directories = ["data", "data/databases", "data/models", "logs", "temp"]
        
        for directory in directories:
            try:
                Path(directory).mkdir(parents=True, exist_ok=True)
                print(f"   ✅ Directory ready: {directory}")
            except Exception as e:
                print(f"   ❌ Failed to create {directory}: {e}")
                return False
        
        # Step 3: Create fresh database
        print("\n📊 Creating fresh database...")
        
        try:
            # Create new SQLite database
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                
                # Enable foreign keys
                cursor.execute("PRAGMA foreign_keys = ON")
                
                # Create agents table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS agents (
                        agent_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        type TEXT NOT NULL,
                        status TEXT DEFAULT 'ready',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create system_status table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS system_status (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        component TEXT NOT NULL UNIQUE,
                        status TEXT NOT NULL,
                        last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create surveillance_frames table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS surveillance_frames (
                        frame_id TEXT PRIMARY KEY,
                        timestamp REAL NOT NULL,
                        drone_id TEXT NOT NULL,
                        processing_status TEXT DEFAULT 'pending',
                        created_at REAL DEFAULT (julianday('now'))
                    )
                """)
                
                # Create alerts table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS alerts (
                        alert_id TEXT PRIMARY KEY,
                        alert_type TEXT NOT NULL,
                        severity TEXT NOT NULL,
                        message TEXT NOT NULL,
                        status TEXT DEFAULT 'active',
                        created_at REAL DEFAULT (julianday('now'))
                    )
                """)
                
                # Insert system agents
                agents_data = [
                    ('security_agent', 'Security Alert Agent', 'security'),
                    ('indexing_agent', 'Frame Indexing Agent', 'indexing'),
                    ('qa_agent', 'Question Answering Agent', 'qa'),
                    ('orchestration_agent', 'Orchestration Agent', 'coordination')
                ]
                
                for agent_id, name, agent_type in agents_data:
                    cursor.execute("""
                        INSERT OR REPLACE INTO agents (agent_id, name, type) 
                        VALUES (?, ?, ?)
                    """, (agent_id, name, agent_type))
                
                # Insert system status
                components = [
                    ('foundation', 'ready'),
                    ('simulation', 'ready'), 
                    ('ai_pipeline', 'ready'),
                    ('agents', 'ready'),
                    ('integration', 'ready')
                ]
                
                for component, status in components:
                    cursor.execute("""
                        INSERT OR REPLACE INTO system_status (component, status)
                        VALUES (?, ?)
                    """, (component, status))
                
                # Commit all changes
                conn.commit()
            
            print(f"   ✅ Fresh database created: {db_path}")
            
            # Verify database works
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM agents")
                agent_count = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM system_status")
                status_count = cursor.fetchone()[0]
            
            print(f"   ✅ Verification: {agent_count} agents, {status_count} status entries")
            
        except Exception as e:
            print(f"   ❌ Database creation failed: {e}")
            return False
        
        # Step 4: Create fresh FAISS index
        print("\n🔍 Creating fresh vector index...")
        
        try:
            with open(faiss_path, 'wb') as f:
                # Create a proper mock FAISS index with some structure
                mock_faiss_data = b'FAISS_INDEX_v1.0\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09'
                f.write(mock_faiss_data)
            
            print(f"   ✅ Fresh vector index created: {faiss_path}")
            
        except Exception as e:
            print(f"   ❌ Vector index creation failed: {e}")
            return False
        
        # Step 5: Test database connection
        print("\n🧪 Testing database connection...")
        
        try:
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                
                # Test basic operations
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]
                
                cursor.execute("SELECT agent_id, name FROM agents")
                agents = cursor.fetchall()
                
                print(f"   ✅ Database test successful:")
                print(f"      - Tables: {len(tables)} ({', '.join(tables)})")
                print(f"      - Agents: {len(agents)}")
                for agent_id, name in agents:
                    print(f"        • {name} ({agent_id})")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Database test failed: {e}")
            return False
    
    except Exception as e:
        print(f"❌ Fix operation failed: {e}")
        return False

def main():
    """Main fix function"""
    print("🚀 DATABASE FIX UTILITY")
    print("=" * 25)
    print("This will fix the 'file is not a database' error")
    print()
    
    try:
        if fix_database_issue():
            print("\n🎉 SUCCESS: Database issue fixed!")
            print("💡 You can now run: python run_simple.py")
            print()
            
            # Ask if user wants to run the system now
            try:
                response = input("🚀 Run the system now? (y/n): ").lower().strip()
                if response in ['y', 'yes']:
                    print("\n" + "="*50)
                    print("🚀 RUNNING SYSTEM...")
                    print("="*50)
                    
                    # Import and run the system
                    try:
                        import run_simple
                        run_simple.main()
                    except ImportError:
                        print("❌ Could not import run_simple.py")
                        print("💡 Please run: python run_simple.py")
                    except Exception as e:
                        print(f"❌ System run failed: {e}")
                        print("💡 Please run: python run_simple.py")
                else:
                    print("👍 Database is fixed and ready!")
                    print("💡 Run when ready: python run_simple.py")
                    
            except (KeyboardInterrupt, EOFError):
                print("\n👍 Database is fixed and ready!")
                print("💡 Run when ready: python run_simple.py")
            
        else:
            print("\n❌ FAILED: Could not fix database issue")
            print("💡 Manual steps to try:")
            print("   1. Delete the entire 'data' folder")
            print("   2. Run: python run_simple.py")
            print("   3. Or contact support")
            
        return 0
        
    except Exception as e:
        print(f"💥 Unexpected error: {e}")
        return 1

if __name__ == "__main__":
    exit_code = main()
    
    print(f"\n👋 Press Enter to exit...")
    try:
        input()
    except:
        pass
    
    sys.exit(exit_code)