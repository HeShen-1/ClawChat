import chromadb
from chromadb.config import Settings
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
import uuid
import asyncio
import aiofiles
import re

from .types import Memory, MemoryImportance, MemoryType
from .embeddings import get_embedding_function
from ..utils.logger import log_info, log_error


class SemanticMemory:
    COLLECTION_NAME = "clawchat_memories"
    MARKDOWN_COLLECTION = "markdown_index"
    
    def __init__(
        self,
        data_dir: str,
        embedding_model: str = "text-embedding-3-small",
        embedding_provider: str = "openai",
        openai_api_key: Optional[str] = None,
        chroma_persist_dir: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
        extra_paths: Optional[list[str]] = None
    ):
        self.data_dir = Path(data_dir)
        
        if chroma_persist_dir:
            self.chroma_dir = Path(chroma_persist_dir)
        else:
            self.chroma_dir = self.data_dir / "chroma"
        
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        
        self.embedding_function = get_embedding_function(
            model=embedding_model,
            api_key=openai_api_key,
            provider=embedding_provider,
            base_url=embedding_base_url
        )
        
        self.client = chromadb.PersistentClient(
            path=str(self.chroma_dir),
            settings=Settings(anonymized_telemetry=False)
        )
        
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"}
        )
        
        self.markdown_collection = self.client.get_or_create_collection(
            name=self.MARKDOWN_COLLECTION,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"}
        )
        
        self.extra_paths = [Path(p) for p in (extra_paths or [])]
        self._index_debounce_task: Optional[asyncio.Task] = None
        self._last_index_time: dict[str, float] = {}
        
        log_info("SemanticMemory", "Initialized", {
            "chroma_dir": str(self.chroma_dir),
            "extra_paths": len(self.extra_paths)
        })
    
    async def add_memory(
        self,
        content: str,
        metadata: Optional[dict] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
        memory_id: Optional[str] = None,
        memory_type: MemoryType = MemoryType.SEMANTIC
    ) -> Memory:
        memory_id = memory_id or str(uuid.uuid4())
        
        memory = Memory(
            id=memory_id,
            content=content,
            metadata=metadata or {},
            importance=importance,
            created_at=datetime.now(),
            last_accessed=datetime.now(),
            memory_type=memory_type
        )
        
        self.collection.add(
            ids=[memory_id],
            documents=[content],
            metadatas=[{
                **memory.metadata,
                "importance": importance.value,
                "created_at": memory.created_at.isoformat(),
                "memory_type": memory_type.value
            }]
        )
        
        log_info("SemanticMemory", "Memory added", {
            "id": memory_id[:8],
            "type": memory_type.value
        })
        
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
    
    async def search_markdown(
        self,
        query: str,
        limit: int = 5
    ) -> list[tuple[str, str, float]]:
        results = self.markdown_collection.query(
            query_texts=[query],
            n_results=limit
        )
        
        matches = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                content = results["documents"][0][i]
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results.get("distances") else 0.0
                source = metadata.get("source", "unknown")
                matches.append((content, source, 1.0 - distance))
        
        return matches
    
    async def search_all(
        self,
        query: str,
        limit: int = 5
    ) -> list[Memory]:
        semantic_results = await self.search(query, limit=limit)
        markdown_results = await self.search_markdown(query, limit=limit)
        
        all_memories = list(semantic_results)
        
        for content, source, score in markdown_results:
            memory = Memory(
                id=f"md_{uuid.uuid4().hex[:8]}",
                content=content,
                metadata={"source": source, "score": score},
                memory_type=MemoryType.DAILY_LOG if "daily" in source else MemoryType.LONG_TERM
            )
            all_memories.append(memory)
        
        all_memories.sort(key=lambda x: x.metadata.get("score", 0), reverse=True)
        return all_memories[:limit]
    
    async def index_markdown_files(
        self,
        workspace_dir: Path,
        debounce_seconds: float = 2.0
    ) -> None:
        if self._index_debounce_task:
            self._index_debounce_task.cancel()
        
        async def do_index():
            await asyncio.sleep(debounce_seconds)
            await self._index_markdown_files_internal(workspace_dir)
        
        self._index_debounce_task = asyncio.create_task(do_index())
    
    async def _index_markdown_files_internal(self, workspace_dir: Path) -> None:
        paths_to_index = []
        
        memory_dir = workspace_dir / "memory"
        if memory_dir.exists():
            paths_to_index.append(memory_dir)
        
        memory_file = workspace_dir / "MEMORY.md"
        if memory_file.exists():
            paths_to_index.append(memory_file)
        
        paths_to_index.extend(self.extra_paths)
        
        total_indexed = 0
        
        for path in paths_to_index:
            if path.is_file() and path.suffix == ".md":
                count = await self._index_single_file(path)
                total_indexed += count
            elif path.is_dir():
                count = await self._index_directory(path)
                total_indexed += count
        
        log_info("SemanticMemory", "Markdown indexing complete", {
            "total_chunks": total_indexed
        })
    
    async def _index_single_file(self, filepath: Path) -> int:
        try:
            file_key = str(filepath)
            mtime = filepath.stat().st_mtime
            
            if file_key in self._last_index_time:
                if self._last_index_time[file_key] >= mtime:
                    return 0
            
            async with aiofiles.open(filepath, mode='r', encoding='utf-8') as f:
                content = await f.read()
            
            chunks = self._chunk_markdown(content)
            
            ids = []
            documents = []
            metadatas = []
            
            for i, chunk in enumerate(chunks):
                if len(chunk.strip()) < 20:
                    continue
                
                chunk_id = f"{filepath.stem}_{i}_{hash(chunk) % 10000}"
                ids.append(chunk_id)
                documents.append(chunk)
                metadatas.append({
                    "source": str(filepath),
                    "chunk_index": i,
                    "indexed_at": datetime.now().isoformat()
                })
            
            if ids:
                existing = self.markdown_collection.get(ids=ids)
                if existing["ids"]:
                    self.markdown_collection.delete(ids=existing["ids"])
                
                self.markdown_collection.add(
                    ids=ids,
                    documents=documents,
                    metadatas=metadatas
                )
            
            self._last_index_time[file_key] = mtime
            return len(ids)
            
        except Exception as e:
            log_error("SemanticMemory", "Failed to index file", {
                "file": str(filepath),
                "error": str(e)
            })
            return 0
    
    async def _index_directory(self, dirpath: Path) -> int:
        total = 0
        for md_file in dirpath.rglob("*.md"):
            total += await self._index_single_file(md_file)
        return total
    
    def _chunk_markdown(self, content: str, max_chunk_size: int = 500) -> list[str]:
        sections = re.split(r'\n(?=#{1,3}\s)', content)
        
        chunks = []
        for section in sections:
            section = section.strip()
            if not section:
                continue
            
            if len(section) <= max_chunk_size:
                chunks.append(section)
            else:
                paragraphs = section.split('\n\n')
                current_chunk = ""
                
                for para in paragraphs:
                    if len(current_chunk) + len(para) + 2 <= max_chunk_size:
                        current_chunk += ("\n\n" if current_chunk else "") + para
                    else:
                        if current_chunk:
                            chunks.append(current_chunk)
                        current_chunk = para
                
                if current_chunk:
                    chunks.append(current_chunk)
        
        return chunks
    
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
    
    async def count_markdown(self) -> int:
        return self.markdown_collection.count()


__all__ = ["SemanticMemory"]
