from .manager import MemoryManager
from .types import (
    Message,
    Memory,
    MemoryType,
    MemoryImportance,
    MemoryContext,
    WorkingMemory,
    MarkdownMemoryEntry,
    MemoryFlushConfig,
    MemorySearchConfig
)
from .conversation import ConversationMemory
from .semantic import SemanticMemory
from .working import WorkingMemoryStore
from .markdown_store import MarkdownMemoryStore
from .embeddings import get_embedding_function, OllamaEmbeddingFunction


def create_memory_manager(config: dict = None) -> MemoryManager:
    config = config or {}
    
    flush_config = None
    if config.get("flush"):
        flush_config = MemoryFlushConfig(
            enabled=config["flush"].get("enabled", True),
            soft_threshold_tokens=config["flush"].get("soft_threshold_tokens", 4000),
            system_prompt=config["flush"].get("system_prompt", "Session nearing compaction. Store durable memories now."),
            prompt=config["flush"].get("prompt", "Write any lasting notes to memory/YYYY-MM-DD.md; reply with NO_REPLY if nothing to store.")
        )
    
    return MemoryManager(
        data_dir=config.get("data_dir", "./data/memory"),
        workspace_dir=config.get("workspace_dir"),
        embedding_model=config.get("embedding_model", "text-embedding-3-small"),
        embedding_provider=config.get("embedding_provider", "openai"),
        openai_api_key=config.get("openai_api_key"),
        chroma_persist_dir=config.get("chroma_persist_dir"),
        embedding_base_url=config.get("embedding_base_url"),
        conversation_max_messages=config.get("conversation_max_messages", 100),
        semantic_top_k=config.get("semantic_top_k", 5),
        working_memory_ttl=config.get("working_memory_ttl", 3600),
        flush_config=flush_config,
        extra_memory_paths=config.get("extra_paths"),
        enable_markdown_memory=config.get("enable_markdown_memory", True)
    )


__all__ = [
    "MemoryManager",
    "Message",
    "Memory",
    "MemoryType",
    "MemoryImportance",
    "MemoryContext",
    "WorkingMemory",
    "MarkdownMemoryEntry",
    "MemoryFlushConfig",
    "MemorySearchConfig",
    "ConversationMemory",
    "SemanticMemory",
    "WorkingMemoryStore",
    "MarkdownMemoryStore",
    "get_embedding_function",
    "OllamaEmbeddingFunction",
    "create_memory_manager",
]
