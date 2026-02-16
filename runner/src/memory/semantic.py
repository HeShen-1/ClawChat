import chromadb
from chromadb.config import Settings
from pathlib import Path
from datetime import datetime
from typing import Optional
import uuid

from .types import Memory, MemoryImportance
from .embeddings import get_embedding_function


class SemanticMemory:
    COLLECTION_NAME = "clawchat_memories"
    
    def __init__(
        self,
        data_dir: str,
        embedding_model: str = "text-embedding-3-small",
        embedding_provider: str = "openai",
        openai_api_key: Optional[str] = None,
        chroma_persist_dir: Optional[str] = None,
        embedding_base_url: Optional[str] = None
    ):
        self.data_dir = Path(data_dir)
        
        if chroma_persist_dir:
            self.chroma_dir = Path(chroma_persist_dir)
        else:
            self.chroma_dir = self.data_dir / "chroma"
        
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=str(self.chroma_dir),
            settings=Settings(anonymized_telemetry=False)
        )
        
        self.embedding_function = get_embedding_function(
            model=embedding_model,
            api_key=openai_api_key,
            provider=embedding_provider,
            base_url=embedding_base_url
        )
        
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"}
        )
    
    async def add_memory(
        self,
        content: str,
        metadata: Optional[dict] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
        memory_id: Optional[str] = None
    ) -> Memory:
        memory_id = memory_id or str(uuid.uuid4())
        
        memory = Memory(
            id=memory_id,
            content=content,
            metadata=metadata or {},
            importance=importance,
            created_at=datetime.now(),
            last_accessed=datetime.now()
        )
        
        self.collection.add(
            ids=[memory_id],
            documents=[content],
            metadatas=[{
                **memory.metadata,
                "importance": importance.value,
                "created_at": memory.created_at.isoformat()
            }]
        )
        
        return memory
    
    async def search(
        self,
        query: str,
        limit: int = 5,
        where: Optional[dict] = None
    ) -> list[Memory]:
        results = self.collection.query(
            query_texts=[query],
            n_results=limit,
            where=where
        )
        
        memories = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                memory = Memory(
                    id=doc_id,
                    content=results["documents"][0][i],
                    metadata=results["metadatas"][0][i] if results["metadatas"] else {},
                    embedding=results["embeddings"][0][i] if results.get("embeddings") else None
                )
                memories.append(memory)
        
        return memories
    
    async def get_memory(self, memory_id: str) -> Optional[Memory]:
        results = self.collection.get(ids=[memory_id])
        
        if not results["ids"]:
            return None
        
        return Memory(
            id=results["ids"][0],
            content=results["documents"][0],
            metadata=results["metadatas"][0] if results["metadatas"] else {}
        )
    
    async def update_memory(
        self,
        memory_id: str,
        content: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> bool:
        existing = await self.get_memory(memory_id)
        if not existing:
            return False
        
        new_content = content or existing.content
        new_metadata = {**existing.metadata, **(metadata or {})}
        
        self.collection.update(
            ids=[memory_id],
            documents=[new_content],
            metadatas=[new_metadata]
        )
        
        return True
    
    async def delete_memory(self, memory_id: str) -> bool:
        try:
            self.collection.delete(ids=[memory_id])
            return True
        except Exception:
            return False
    
    async def delete_by_metadata(self, where: dict) -> int:
        results = self.collection.get(where=where)
        count = len(results["ids"])
        
        if count > 0:
            self.collection.delete(ids=results["ids"])
        
        return count
    
    async def get_all_memories(self, limit: int = 1000) -> list[Memory]:
        results = self.collection.get(limit=limit)
        
        memories = []
        for i, doc_id in enumerate(results["ids"]):
            memories.append(Memory(
                id=doc_id,
                content=results["documents"][i],
                metadata=results["metadatas"][i] if results["metadatas"] else {}
            ))
        
        return memories
    
    async def count(self) -> int:
        return self.collection.count()


__all__ = ["SemanticMemory"]
