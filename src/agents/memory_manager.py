"""
Agent Memory and Conversation Management System

This module provides comprehensive memory management capabilities for LangChain agents,
including conversation history, context persistence, and intelligent memory optimization.
"""

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, asdict
from pathlib import Path
from abc import ABC, abstractmethod
import uuid
from enum import Enum

from ..utils.logger import setup_logger
from ..config.config import get_config

logger = setup_logger(__name__)
config = get_config()


class MemoryType(Enum):
    """Types of memory storage."""
    SHORT_TERM = "short_term"  # Current conversation
    LONG_TERM = "long_term"    # Persistent across sessions
    WORKING = "working"        # Active processing context
    EPISODIC = "episodic"      # Event-based memories
    SEMANTIC = "semantic"      # Knowledge and facts


class MemoryImportance(Enum):
    """Memory importance levels for retention decisions."""
    CRITICAL = 5
    HIGH = 4
    MEDIUM = 3
    LOW = 2
    TRIVIAL = 1


@dataclass
class MemoryItem:
    """Individual memory item with metadata."""
    id: str
    agent_id: str
    memory_type: MemoryType
    content: Dict[str, Any]
    importance: MemoryImportance
    timestamp: datetime
    last_accessed: Optional[datetime] = None
    access_count: int = 0
    tags: List[str] = None
    expires_at: Optional[datetime] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ConversationContext:
    """Current conversation context and state."""
    conversation_id: str
    agent_id: str
    user_id: Optional[str]
    started_at: datetime
    last_activity: datetime
    turn_count: int = 0
    context_summary: str = ""
    active_topics: List[str] = None
    sentiment: str = "neutral"
    confidence_level: float = 1.0
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.active_topics is None:
            self.active_topics = []
        if self.metadata is None:
            self.metadata = {}


class MemoryStore(ABC):
    """Abstract base class for memory storage backends."""

    @abstractmethod
    async def store_memory(self, memory: MemoryItem) -> bool:
        """Store a memory item."""
        pass

    @abstractmethod
    async def retrieve_memories(
        self,
        agent_id: str,
        memory_type: Optional[MemoryType] = None,
        limit: int = 100,
        since: Optional[datetime] = None
    ) -> List[MemoryItem]:
        """Retrieve memories by criteria."""
        pass

    @abstractmethod
    async def search_memories(
        self,
        agent_id: str,
        query: str,
        memory_types: Optional[List[MemoryType]] = None,
        limit: int = 50
    ) -> List[MemoryItem]:
        """Search memories by content."""
        pass

    @abstractmethod
    async def update_memory(self, memory_id: str, updates: Dict[str, Any]) -> bool:
        """Update memory item."""
        pass

    @abstractmethod
    async def delete_memory(self, memory_id: str) -> bool:
        """Delete memory item."""
        pass


class SQLiteMemoryStore(MemoryStore):
    """SQLite-based memory storage implementation."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or config.database.path
        self._init_memory_tables()
        logger.info(f"Initialized SQLite memory store at {self.db_path}")

    def _init_memory_tables(self):
        """Initialize memory storage tables."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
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
                    metadata TEXT,
                    FOREIGN KEY (agent_id) REFERENCES agents (agent_id)
                );

                CREATE TABLE IF NOT EXISTS conversation_contexts (
                    conversation_id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    user_id TEXT,
                    started_at REAL NOT NULL,
                    last_activity REAL NOT NULL,
                    turn_count INTEGER DEFAULT 0,
                    context_summary TEXT,
                    active_topics TEXT,
                    sentiment TEXT DEFAULT 'neutral',
                    confidence_level REAL DEFAULT 1.0,
                    metadata TEXT,
                    FOREIGN KEY (agent_id) REFERENCES agents (agent_id)
                );

                CREATE INDEX IF NOT EXISTS idx_memories_agent_type 
                ON agent_memories (agent_id, memory_type);
                CREATE INDEX IF NOT EXISTS idx_memories_timestamp 
                ON agent_memories (timestamp);
                CREATE INDEX IF NOT EXISTS idx_memories_importance 
                ON agent_memories (importance);
                CREATE INDEX IF NOT EXISTS idx_conversations_agent 
                ON conversation_contexts (agent_id);
            """)

    async def store_memory(self, memory: MemoryItem) -> bool:
        """Store a memory item in SQLite."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO agent_memories 
                    (id, agent_id, memory_type, content, importance, timestamp,
                     last_accessed, access_count, tags, expires_at, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    memory.id,
                    memory.agent_id,
                    memory.memory_type.value,
                    json.dumps(memory.content),
                    memory.importance.value,
                    memory.timestamp.timestamp(),
                    memory.last_accessed.timestamp() if memory.last_accessed else None,
                    memory.access_count,
                    json.dumps(memory.tags),
                    memory.expires_at.timestamp() if memory.expires_at else None,
                    json.dumps(memory.metadata)
                ))
            
            logger.debug(f"Stored memory {memory.id} for agent {memory.agent_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store memory {memory.id}: {e}")
            return False

    async def retrieve_memories(
        self,
        agent_id: str,
        memory_type: Optional[MemoryType] = None,
        limit: int = 100,
        since: Optional[datetime] = None
    ) -> List[MemoryItem]:
        """Retrieve memories by criteria."""
        try:
            query = "SELECT * FROM agent_memories WHERE agent_id = ?"
            params = [agent_id]
            
            if memory_type:
                query += " AND memory_type = ?"
                params.append(memory_type.value)
            
            if since:
                query += " AND timestamp >= ?"
                params.append(since.timestamp())
            
            # Filter out expired memories
            query += " AND (expires_at IS NULL OR expires_at > ?)"
            params.append(datetime.now().timestamp())
            
            query += " ORDER BY importance DESC, timestamp DESC LIMIT ?"
            params.append(limit)
            
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(query, params).fetchall()
                
                memories = []
                for row in rows:
                    # Update access tracking
                    conn.execute("""
                        UPDATE agent_memories 
                        SET last_accessed = ?, access_count = access_count + 1 
                        WHERE id = ?
                    """, (datetime.now().timestamp(), row['id']))
                    
                    memory = MemoryItem(
                        id=row['id'],
                        agent_id=row['agent_id'],
                        memory_type=MemoryType(row['memory_type']),
                        content=json.loads(row['content']),
                        importance=MemoryImportance(row['importance']),
                        timestamp=datetime.fromtimestamp(row['timestamp']),
                        last_accessed=datetime.fromtimestamp(row['last_accessed']) if row['last_accessed'] else None,
                        access_count=row['access_count'],
                        tags=json.loads(row['tags']) if row['tags'] else [],
                        expires_at=datetime.fromtimestamp(row['expires_at']) if row['expires_at'] else None,
                        metadata=json.loads(row['metadata']) if row['metadata'] else {}
                    )
                    memories.append(memory)
                
                conn.commit()
                logger.debug(f"Retrieved {len(memories)} memories for agent {agent_id}")
                return memories
                
        except Exception as e:
            logger.error(f"Failed to retrieve memories for agent {agent_id}: {e}")
            return []

    async def search_memories(
        self,
        agent_id: str,
        query: str,
        memory_types: Optional[List[MemoryType]] = None,
        limit: int = 50
    ) -> List[MemoryItem]:
        """Search memories by content using FTS."""
        try:
            # Simple text search in content - could be enhanced with FTS
            sql_query = """
                SELECT * FROM agent_memories 
                WHERE agent_id = ? AND (content LIKE ? OR json_extract(content, '$.text') LIKE ?)
            """
            params = [agent_id, f"%{query}%", f"%{query}%"]
            
            if memory_types:
                placeholders = ",".join("?" * len(memory_types))
                sql_query += f" AND memory_type IN ({placeholders})"
                params.extend([mt.value for mt in memory_types])
            
            # Filter out expired memories
            sql_query += " AND (expires_at IS NULL OR expires_at > ?)"
            params.append(datetime.now().timestamp())
            
            sql_query += " ORDER BY importance DESC, timestamp DESC LIMIT ?"
            params.append(limit)
            
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(sql_query, params).fetchall()
                
                memories = []
                for row in rows:
                    memory = MemoryItem(
                        id=row['id'],
                        agent_id=row['agent_id'],
                        memory_type=MemoryType(row['memory_type']),
                        content=json.loads(row['content']),
                        importance=MemoryImportance(row['importance']),
                        timestamp=datetime.fromtimestamp(row['timestamp']),
                        last_accessed=datetime.fromtimestamp(row['last_accessed']) if row['last_accessed'] else None,
                        access_count=row['access_count'],
                        tags=json.loads(row['tags']) if row['tags'] else [],
                        expires_at=datetime.fromtimestamp(row['expires_at']) if row['expires_at'] else None,
                        metadata=json.loads(row['metadata']) if row['metadata'] else {}
                    )
                    memories.append(memory)
                
                logger.debug(f"Found {len(memories)} memories matching query '{query}'")
                return memories
                
        except Exception as e:
            logger.error(f"Failed to search memories: {e}")
            return []

    async def update_memory(self, memory_id: str, updates: Dict[str, Any]) -> bool:
        """Update memory item."""
        try:
            # Build dynamic update query
            set_clauses = []
            params = []
            
            for field, value in updates.items():
                if field in ['content', 'tags', 'metadata']:
                    set_clauses.append(f"{field} = ?")
                    params.append(json.dumps(value))
                elif field in ['timestamp', 'last_accessed', 'expires_at']:
                    set_clauses.append(f"{field} = ?")
                    params.append(value.timestamp() if isinstance(value, datetime) else value)
                else:
                    set_clauses.append(f"{field} = ?")
                    params.append(value)
            
            if not set_clauses:
                return True
                
            params.append(memory_id)
            query = f"UPDATE agent_memories SET {', '.join(set_clauses)} WHERE id = ?"
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(query, params)
                success = cursor.rowcount > 0
                
            logger.debug(f"Updated memory {memory_id}: {success}")
            return success
            
        except Exception as e:
            logger.error(f"Failed to update memory {memory_id}: {e}")
            return False

    async def delete_memory(self, memory_id: str) -> bool:
        """Delete memory item."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("DELETE FROM agent_memories WHERE id = ?", (memory_id,))
                success = cursor.rowcount > 0
                
            logger.debug(f"Deleted memory {memory_id}: {success}")
            return success
            
        except Exception as e:
            logger.error(f"Failed to delete memory {memory_id}: {e}")
            return False


class ConversationManager:
    """Manages conversation contexts and history."""

    def __init__(self, memory_store: MemoryStore):
        self.memory_store = memory_store
        self.active_conversations: Dict[str, ConversationContext] = {}
        logger.info("Initialized conversation manager")

    async def start_conversation(
        self,
        agent_id: str,
        user_id: Optional[str] = None,
        conversation_id: Optional[str] = None
    ) -> ConversationContext:
        """Start a new conversation context."""
        try:
            conv_id = conversation_id or str(uuid.uuid4())
            now = datetime.now()
            
            context = ConversationContext(
                conversation_id=conv_id,
                agent_id=agent_id,
                user_id=user_id,
                started_at=now,
                last_activity=now
            )
            
            self.active_conversations[conv_id] = context
            await self._persist_conversation(context)
            
            logger.info(f"Started conversation {conv_id} for agent {agent_id}")
            return context
            
        except Exception as e:
            logger.error(f"Failed to start conversation: {e}")
            raise

    async def update_conversation(
        self,
        conversation_id: str,
        **updates
    ) -> bool:
        """Update conversation context."""
        try:
            if conversation_id in self.active_conversations:
                context = self.active_conversations[conversation_id]
                
                # Update fields
                for field, value in updates.items():
                    if hasattr(context, field):
                        setattr(context, field, value)
                
                context.last_activity = datetime.now()
                context.turn_count += 1
                
                await self._persist_conversation(context)
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to update conversation {conversation_id}: {e}")
            return False

    async def end_conversation(self, conversation_id: str) -> bool:
        """End and archive conversation."""
        try:
            if conversation_id in self.active_conversations:
                context = self.active_conversations[conversation_id]
                
                # Store conversation summary as memory
                summary_memory = MemoryItem(
                    id=f"conv_summary_{conversation_id}",
                    agent_id=context.agent_id,
                    memory_type=MemoryType.EPISODIC,
                    content={
                        "type": "conversation_summary",
                        "conversation_id": conversation_id,
                        "duration": (context.last_activity - context.started_at).total_seconds(),
                        "turn_count": context.turn_count,
                        "summary": context.context_summary,
                        "topics": context.active_topics,
                        "sentiment": context.sentiment
                    },
                    importance=MemoryImportance.MEDIUM,
                    timestamp=context.last_activity,
                    tags=["conversation", "summary"] + context.active_topics
                )
                
                await self.memory_store.store_memory(summary_memory)
                del self.active_conversations[conversation_id]
                
                logger.info(f"Ended conversation {conversation_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to end conversation {conversation_id}: {e}")
            return False

    async def get_conversation_history(
        self,
        agent_id: str,
        conversation_id: Optional[str] = None,
        limit: int = 50
    ) -> List[MemoryItem]:
        """Get conversation history."""
        try:
            memories = await self.memory_store.retrieve_memories(
                agent_id=agent_id,
                memory_type=MemoryType.SHORT_TERM,
                limit=limit
            )
            
            if conversation_id:
                memories = [
                    m for m in memories 
                    if m.metadata.get("conversation_id") == conversation_id
                ]
            
            return memories
            
        except Exception as e:
            logger.error(f"Failed to get conversation history: {e}")
            return []

    async def _persist_conversation(self, context: ConversationContext):
        """Persist conversation context to database."""
        try:
            with sqlite3.connect(self.memory_store.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO conversation_contexts
                    (conversation_id, agent_id, user_id, started_at, last_activity,
                     turn_count, context_summary, active_topics, sentiment, 
                     confidence_level, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    context.conversation_id,
                    context.agent_id,
                    context.user_id,
                    context.started_at.timestamp(),
                    context.last_activity.timestamp(),
                    context.turn_count,
                    context.context_summary,
                    json.dumps(context.active_topics),
                    context.sentiment,
                    context.confidence_level,
                    json.dumps(context.metadata)
                ))
                
        except Exception as e:
            logger.error(f"Failed to persist conversation context: {e}")


class MemoryManager:
    """Main memory management system for LangChain agents."""

    def __init__(self, memory_store: Optional[MemoryStore] = None):
        self.memory_store = memory_store or SQLiteMemoryStore()
        self.conversation_manager = ConversationManager(self.memory_store)
        self._cleanup_interval = timedelta(hours=1)
        self._last_cleanup = datetime.now()
        logger.info("Initialized memory manager")

    async def add_memory(
        self,
        agent_id: str,
        content: Dict[str, Any],
        memory_type: MemoryType = MemoryType.SHORT_TERM,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
        tags: Optional[List[str]] = None,
        expires_after: Optional[timedelta] = None,
        conversation_id: Optional[str] = None
    ) -> str:
        """Add new memory item."""
        try:
            memory_id = str(uuid.uuid4())
            now = datetime.now()
            
            # Set expiration based on memory type and explicit duration
            expires_at = None
            if expires_after:
                expires_at = now + expires_after
            elif memory_type == MemoryType.SHORT_TERM:
                expires_at = now + timedelta(hours=24)
            elif memory_type == MemoryType.WORKING:
                expires_at = now + timedelta(hours=4)
            
            # Add conversation context to metadata
            metadata = {}
            if conversation_id:
                metadata["conversation_id"] = conversation_id
            
            memory = MemoryItem(
                id=memory_id,
                agent_id=agent_id,
                memory_type=memory_type,
                content=content,
                importance=importance,
                timestamp=now,
                tags=tags or [],
                expires_at=expires_at,
                metadata=metadata
            )
            
            success = await self.memory_store.store_memory(memory)
            if success:
                logger.debug(f"Added memory {memory_id} for agent {agent_id}")
                return memory_id
            else:
                raise Exception("Failed to store memory")
                
        except Exception as e:
            logger.error(f"Failed to add memory for agent {agent_id}: {e}")
            raise

    async def get_relevant_memories(
        self,
        agent_id: str,
        query: Optional[str] = None,
        memory_types: Optional[List[MemoryType]] = None,
        importance_threshold: MemoryImportance = MemoryImportance.LOW,
        limit: int = 20
    ) -> List[MemoryItem]:
        """Get relevant memories for current context."""
        try:
            if query:
                # Search by content
                memories = await self.memory_store.search_memories(
                    agent_id=agent_id,
                    query=query,
                    memory_types=memory_types,
                    limit=limit
                )
            else:
                # Get recent memories
                memories = await self.memory_store.retrieve_memories(
                    agent_id=agent_id,
                    memory_type=memory_types[0] if memory_types and len(memory_types) == 1 else None,
                    limit=limit
                )
            
            # Filter by importance
            filtered = [
                m for m in memories 
                if m.importance.value >= importance_threshold.value
            ]
            
            logger.debug(f"Retrieved {len(filtered)} relevant memories for agent {agent_id}")
            return filtered
            
        except Exception as e:
            logger.error(f"Failed to get relevant memories: {e}")
            return []

    async def cleanup_expired_memories(self) -> int:
        """Clean up expired and low-importance memories."""
        try:
            if datetime.now() - self._last_cleanup < self._cleanup_interval:
                return 0
            
            # This would need custom implementation in memory store
            # For now, expired memories are filtered out during retrieval
            self._last_cleanup = datetime.now()
            
            logger.info("Completed memory cleanup")
            return 0
            
        except Exception as e:
            logger.error(f"Failed to cleanup memories: {e}")
            return 0

    async def get_memory_stats(self, agent_id: str) -> Dict[str, Any]:
        """Get memory usage statistics for an agent."""
        try:
            with sqlite3.connect(self.memory_store.db_path) as conn:
                cursor = conn.execute("""
                    SELECT 
                        memory_type,
                        importance,
                        COUNT(*) as count,
                        AVG(access_count) as avg_access
                    FROM agent_memories 
                    WHERE agent_id = ? AND (expires_at IS NULL OR expires_at > ?)
                    GROUP BY memory_type, importance
                """, (agent_id, datetime.now().timestamp()))
                
                stats = {
                    "total_memories": 0,
                    "by_type": {},
                    "by_importance": {},
                    "avg_access": 0.0
                }
                
                for row in cursor.fetchall():
                    memory_type, importance, count, avg_access = row
                    stats["total_memories"] += count
                    stats["by_type"][memory_type] = stats["by_type"].get(memory_type, 0) + count
                    stats["by_importance"][str(importance)] = stats["by_importance"].get(str(importance), 0) + count
                    stats["avg_access"] += avg_access or 0
                
                if stats["total_memories"] > 0:
                    stats["avg_access"] /= len(cursor.fetchall()) or 1
                
                logger.debug(f"Generated memory stats for agent {agent_id}")
                return stats
                
        except Exception as e:
            logger.error(f"Failed to generate memory stats: {e}")
            return {"total_memories": 0, "by_type": {}, "by_importance": {}, "avg_access": 0.0}


# Factory function for easy instantiation
def create_memory_manager(memory_store: Optional[MemoryStore] = None) -> MemoryManager:
    """Create a memory manager instance."""
    return MemoryManager(memory_store)