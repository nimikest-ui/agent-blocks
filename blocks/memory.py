"""
Memory Blocks - Multiple implementations for different storage backends.
Vector databases, SQL, Redis, in-memory.
"""
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry
from typing import Dict, Any, List
import json
import os


# ============================================================================
# VARIANT 1: ChromaDB (Vector database for semantic search)
# ============================================================================

@BlockRegistry.register
class ChromaMemoryBlock(Block):
    """Vector memory using ChromaDB for semantic search"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None
        self.collection = None
    
    def _init_client(self):
        if self.client is None:
            try:
                import chromadb
                persist_dir = self.config.get("persist_directory", "./chroma_db")
                self.client = chromadb.PersistentClient(path=persist_dir)
                
                collection_name = self.config.get("collection_name", "agent_memory")
                self.collection = self.client.get_or_create_collection(
                    name=collection_name,
                    metadata={"description": "Agent episodic memory"}
                )
            except ImportError:
                raise ImportError("chromadb not installed: pip install chromadb")
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()
        
        action = inputs.get("action", "query")  # store, query, delete
        
        try:
            if action == "store":
                return self._store(inputs)
            elif action == "query":
                return self._query(inputs)
            elif action == "delete":
                return self._delete(inputs)
            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")
        
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))
    
    def _store(self, inputs: Dict[str, Any]) -> BlockResult:
        """Store document in vector DB"""
        document = inputs.get("document", "")
        metadata = inputs.get("metadata", {})
        doc_id = inputs.get("id", None)
        
        if not doc_id:
            import hashlib
            doc_id = hashlib.md5(document.encode()).hexdigest()[:16]
        
        self.collection.add(
            documents=[document],
            metadatas=[metadata],
            ids=[doc_id]
        )
        
        return BlockResult(
            success=True,
            data={"stored_id": doc_id},
            metadata={"collection_size": self.collection.count()}
        )
    
    def _query(self, inputs: Dict[str, Any]) -> BlockResult:
        """Semantic search in vector DB"""
        query_text = inputs.get("query", "")
        n_results = inputs.get("n_results", 5)
        
        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results
        )
        
        return BlockResult(
            success=True,
            data={
                "results": results["documents"][0],
                "metadatas": results["metadatas"][0],
                "distances": results["distances"][0]
            }
        )
    
    def _delete(self, inputs: Dict[str, Any]) -> BlockResult:
        """Delete document(s) from vector DB"""
        doc_ids = inputs.get("ids", [])
        
        if doc_ids:
            self.collection.delete(ids=doc_ids)
        
        return BlockResult(
            success=True,
            data={"deleted_count": len(doc_ids)}
        )
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="ChromaMemoryBlock",
            category="memory",
            description="Vector database memory using ChromaDB for semantic search",
            input_ports=["action", "document", "query", "metadata"],
            output_ports=["result"],
            config_schema={
                "persist_directory": {"type": "string", "default": "./chroma_db"},
                "collection_name": {"type": "string", "default": "agent_memory"}
            },
            icon="💾",
            color="#6366F1",
            port_types={"action": "text", "document": "text", "query": "text", "metadata": "dict", "result": "dict"},
        )


# ============================================================================
# VARIANT 2: SQLite (Relational database for structured data)
# ============================================================================

@BlockRegistry.register
class SQLiteMemoryBlock(Block):
    """Structured memory using SQLite"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.conn = None
        self.cursor = None
    
    def _init_db(self):
        if self.conn is None:
            import sqlite3
            db_path = self.config.get("database_path", "./agent_memory.db")
            self.conn = sqlite3.connect(db_path)
            self.cursor = self.conn.cursor()
            
            # Create tables
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    user_input TEXT,
                    agent_response TEXT,
                    task_type TEXT,
                    quality REAL,
                    metadata TEXT
                )
            ''')
            
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT,
                    content TEXT,
                    confidence REAL,
                    source TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            self.conn.commit()
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_db()
        
        action = inputs.get("action", "query")  # store_episode, store_fact, query
        
        try:
            if action == "store_episode":
                return self._store_episode(inputs)
            elif action == "store_fact":
                return self._store_fact(inputs)
            elif action == "query":
                return self._query(inputs)
            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")
        
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))
    
    def _store_episode(self, inputs: Dict[str, Any]) -> BlockResult:
        """Store interaction episode"""
        self.cursor.execute('''
            INSERT INTO episodes (user_input, agent_response, task_type, quality, metadata)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            inputs.get("user_input", ""),
            inputs.get("agent_response", ""),
            inputs.get("task_type", ""),
            inputs.get("quality", 0.0),
            json.dumps(inputs.get("metadata", {}))
        ))
        self.conn.commit()
        
        return BlockResult(
            success=True,
            data={"episode_id": self.cursor.lastrowid}
        )
    
    def _store_fact(self, inputs: Dict[str, Any]) -> BlockResult:
        """Store a fact"""
        self.cursor.execute('''
            INSERT INTO facts (subject, content, confidence, source)
            VALUES (?, ?, ?, ?)
        ''', (
            inputs.get("subject", ""),
            inputs.get("content", ""),
            inputs.get("confidence", 1.0),
            inputs.get("source", "user")
        ))
        self.conn.commit()
        
        return BlockResult(
            success=True,
            data={"fact_id": self.cursor.lastrowid}
        )
    
    def _query(self, inputs: Dict[str, Any]) -> BlockResult:
        """Query episodes or facts"""
        query_type = inputs.get("query_type", "episodes")  # episodes or facts
        limit = inputs.get("limit", 10)
        
        if query_type == "episodes":
            task_type = inputs.get("task_type")
            if task_type:
                self.cursor.execute('''
                    SELECT * FROM episodes WHERE task_type = ? 
                    ORDER BY timestamp DESC LIMIT ?
                ''', (task_type, limit))
            else:
                self.cursor.execute('''
                    SELECT * FROM episodes ORDER BY timestamp DESC LIMIT ?
                ''', (limit,))
        else:  # facts
            subject = inputs.get("subject")
            if subject:
                self.cursor.execute('''
                    SELECT * FROM facts WHERE subject LIKE ? 
                    ORDER BY confidence DESC LIMIT ?
                ''', (f"%{subject}%", limit))
            else:
                self.cursor.execute('''
                    SELECT * FROM facts ORDER BY timestamp DESC LIMIT ?
                ''', (limit,))
        
        rows = self.cursor.fetchall()
        
        return BlockResult(
            success=True,
            data={"results": rows, "count": len(rows)}
        )
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="SQLiteMemoryBlock",
            category="memory",
            description="Structured relational memory using SQLite",
            input_ports=["action", "user_input", "agent_response", "task_type"],
            output_ports=["result"],
            config_schema={
                "database_path": {"type": "string", "default": "./agent_memory.db"}
            },
            icon="🗄️",
            color="#3B82F6",
            port_types={"action": "text", "user_input": "text", "agent_response": "text", "task_type": "text", "result": "dict"},
        )


# ============================================================================
# VARIANT 3: Redis (Fast in-memory cache with persistence)
# ============================================================================

@BlockRegistry.register
class RedisMemoryBlock(Block):
    """Fast cache memory using Redis"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None
    
    def _init_client(self):
        if self.client is None:
            try:
                import redis
                self.client = redis.Redis(
                    host=self.config.get("host", "localhost"),
                    port=self.config.get("port", 6379),
                    db=self.config.get("db", 0),
                    decode_responses=True
                )
            except ImportError:
                raise ImportError("redis package not installed: pip install redis")
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()
        
        action = inputs.get("action", "get")  # set, get, delete, lpush, lrange
        
        try:
            if action == "set":
                return self._set(inputs)
            elif action == "get":
                return self._get(inputs)
            elif action == "delete":
                return self._delete(inputs)
            elif action == "lpush":
                return self._lpush(inputs)
            elif action == "lrange":
                return self._lrange(inputs)
            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")
        
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))
    
    def _set(self, inputs: Dict[str, Any]) -> BlockResult:
        """Set key-value with optional TTL"""
        key = inputs.get("key", "")
        value = inputs.get("value", "")
        ttl = inputs.get("ttl", None)  # seconds
        
        if ttl:
            self.client.setex(key, ttl, value)
        else:
            self.client.set(key, value)
        
        return BlockResult(success=True, data={"key": key, "set": True})
    
    def _get(self, inputs: Dict[str, Any]) -> BlockResult:
        """Get value by key"""
        key = inputs.get("key", "")
        value = self.client.get(key)
        
        return BlockResult(
            success=True,
            data={"key": key, "value": value, "found": value is not None}
        )
    
    def _delete(self, inputs: Dict[str, Any]) -> BlockResult:
        """Delete key(s)"""
        keys = inputs.get("keys", [])
        count = self.client.delete(*keys)
        
        return BlockResult(success=True, data={"deleted_count": count})
    
    def _lpush(self, inputs: Dict[str, Any]) -> BlockResult:
        """Push to list (for conversation history)"""
        key = inputs.get("key", "")
        value = inputs.get("value", "")
        
        self.client.lpush(key, value)
        
        # Trim to max length if specified
        max_length = inputs.get("max_length")
        if max_length:
            self.client.ltrim(key, 0, max_length - 1)
        
        return BlockResult(success=True, data={"key": key, "pushed": True})
    
    def _lrange(self, inputs: Dict[str, Any]) -> BlockResult:
        """Get list range"""
        key = inputs.get("key", "")
        start = inputs.get("start", 0)
        end = inputs.get("end", -1)
        
        values = self.client.lrange(key, start, end)
        
        return BlockResult(success=True, data={"values": values})
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="RedisMemoryBlock",
            category="memory",
            description="Fast in-memory cache using Redis",
            input_ports=["action", "key", "value", "ttl"],
            output_ports=["result"],
            config_schema={
                "host": {"type": "string", "default": "localhost"},
                "port": {"type": "integer", "default": 6379},
                "db": {"type": "integer", "default": 0}
            },
            icon="⚡",
            color="#DC2626",
            port_types={"action": "text", "key": "text", "value": "any", "ttl": "any", "result": "dict"},
        )


# ============================================================================
# VARIANT 4: In-Memory (Simple Python dict, no persistence)
# ============================================================================

@BlockRegistry.register
class InMemoryBlock(Block):
    """Simple in-memory storage using Python dict"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.storage = {}
        self.lists = {}
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "get")
        
        try:
            if action == "set":
                key = inputs.get("key", "")
                value = inputs.get("value", "")
                self.storage[key] = value
                return BlockResult(success=True, data={"key": key, "set": True})
            
            elif action == "get":
                key = inputs.get("key", "")
                value = self.storage.get(key)
                return BlockResult(success=True, data={"key": key, "value": value})
            
            elif action == "delete":
                keys = inputs.get("keys", [])
                count = 0
                for key in keys:
                    if key in self.storage:
                        del self.storage[key]
                        count += 1
                return BlockResult(success=True, data={"deleted_count": count})
            
            elif action == "append":
                key = inputs.get("key", "")
                value = inputs.get("value", "")
                if key not in self.lists:
                    self.lists[key] = []
                self.lists[key].append(value)
                
                max_length = inputs.get("max_length")
                if max_length and len(self.lists[key]) > max_length:
                    self.lists[key] = self.lists[key][-max_length:]
                
                return BlockResult(success=True, data={"key": key, "appended": True})
            
            elif action == "get_list":
                key = inputs.get("key", "")
                values = self.lists.get(key, [])
                return BlockResult(success=True, data={"values": values})
            
            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")
        
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="InMemoryBlock",
            category="memory",
            description="Simple in-memory storage (no persistence)",
            input_ports=["action", "key", "value"],
            output_ports=["result"],
            config_schema={},
            icon="🧠",
            color="#8B5CF6",
            port_types={"action": "text", "key": "text", "value": "any", "result": "dict"},
        )
