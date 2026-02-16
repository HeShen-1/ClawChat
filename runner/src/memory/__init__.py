from .manager import MemoryManager
from .types import (
    Message,
    Memory,
    MemoryType,
    MemoryImportance,
    MemoryContext,
    WorkingMemory
)
from .conversation import ConversationMemory
from .semantic import SemanticMemory
from .working import WorkingMemoryStore
from .embeddings import get_embedding_function, OllamaEmbeddingFunction


def create_memory_manager(config: dict = None) -> MemoryManager:
    config = config or {}
    return MemoryManager(
        data_dir=config.get("data_dir", "./data/memory"),
        embedding_model=config.get("embedding_model", "text-embedding-3-small"),
        embedding_provider=config.get("embedding_provider", "openai"),
        openai_api_key=config.get("openai_api_key"),
        chroma_persist_dir=config.get("chroma_persist_dir"),
        embedding_base_url=config.get("embedding_base_url"),
        conversation_max_messages=config.get("conversation_max_messages", 100),
        semantic_top_k=config.get("semantic_top_k", 5),
        working_memory_ttl=config.get("working_memory_ttl", 3600)
    )


__all__ = [
    "MemoryManager",
    "Message",
    "Memory",
    "MemoryType",
    "MemoryImportance",
    "MemoryContext",
    "WorkingMemory",
    "ConversationMemory",
    "SemanticMemory",
    "WorkingMemoryStore",
    "get_embedding_function",
    "OllamaEmbeddingFunction",
    "create_memory_manager",
]
