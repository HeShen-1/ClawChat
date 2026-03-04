from typing import Optional, Any
from pathlib import Path
from datetime import datetime

from .types import (
    Memory, MemoryContext, MemoryImportance, MemoryType,
    MemoryFlushConfig, MarkdownMemoryEntry
)
from .conversation import ConversationMemory
from .semantic import SemanticMemory
from .working import WorkingMemoryStore
from .markdown_store import MarkdownMemoryStore
from ..utils.logger import log_info, log_error


class MemoryManager:
    def __init__(
        self,
        data_dir: str,
        workspace_dir: Optional[str] = None,
        embedding_model: str = "text-embedding-3-small",
        embedding_provider: str = "openai",
        openai_api_key: Optional[str] = None,
        chroma_persist_dir: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
        conversation_max_messages: int = 100,
        semantic_top_k: int = 5,
        working_memory_ttl: int = 3600,
        flush_config: Optional[MemoryFlushConfig] = None,
        extra_memory_paths: Optional[list[str]] = None,
        enable_markdown_memory: bool = True
    ):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.workspace_dir = Path(workspace_dir) if workspace_dir else self.data_dir / "workspace"
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        
        self.conversation = ConversationMemory(
            data_dir=data_dir,
            max_history_per_session=conversation_max_messages
        )
        
        self.semantic = SemanticMemory(
            data_dir=data_dir,
            embedding_model=embedding_model,
            embedding_provider=embedding_provider,
            openai_api_key=openai_api_key,
            chroma_persist_dir=chroma_persist_dir,
            embedding_base_url=embedding_base_url,
            extra_paths=extra_memory_paths
        )
        
        self.working = WorkingMemoryStore(default_ttl=working_memory_ttl)
        self.semantic_top_k = semantic_top_k
        
        self.flush_config = flush_config or MemoryFlushConfig()
        
        self.enable_markdown_memory = enable_markdown_memory
        if enable_markdown_memory:
            self.markdown_store = MarkdownMemoryStore(
                workspace_dir=str(self.workspace_dir)
            )
        else:
            self.markdown_store = None
        
        self._compaction_triggered: dict[str, bool] = {}
        
        log_info("MemoryManager", "Initialized", {
            "data_dir": str(self.data_dir),
            "workspace_dir": str(self.workspace_dir),
            "markdown_enabled": enable_markdown_memory
        })
    
    async def get_context(
        self,
        chat_id: str,
        query: Optional[str] = None,
        include_semantic: bool = True,
        semantic_limit: Optional[int] = None,
        include_daily: bool = True,
        include_long_term: bool = True,
        chat_type: str = "private"
    ) -> MemoryContext:
        working_memory = self.working.get_all(user_id=chat_id)
        user_preferences = self.working.get_all_preferences(chat_id)
        
        relevant_memories = []
        if include_semantic and query:
            try:
                relevant_memories = await self.semantic.search_all(
                    query=query,
                    limit=semantic_limit or self.semantic_top_k
                )
            except Exception as e:
                log_error("MemoryManager", "Semantic search failed, skipping", {
                    "chat_id": chat_id,
                    "error": str(e)
                })
        
        daily_memories = []
        long_term_memories = []
        
        if self.markdown_store and self.enable_markdown_memory:
            if include_daily:
                try:
                    daily_memories = await self.markdown_store.read_recent_daily_logs(days=2)
                except Exception as e:
                    log_error("MemoryManager", "Failed to read daily logs", {"error": str(e)})
            
            if include_long_term and chat_type == "private":
                try:
                    long_term_memories = await self.markdown_store.read_long_term_memory()
                except Exception as e:
                    log_error("MemoryManager", "Failed to read long-term memory", {"error": str(e)})
        
        return MemoryContext(
            conversation_history=[],
            relevant_memories=relevant_memories,
            working_memory=working_memory,
            user_preferences=user_preferences,
            daily_memories=daily_memories,
            long_term_memories=long_term_memories
        )
    
    async def add_message(
        self,
        chat_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None
    ) -> None:
        await self.conversation.add_message(
            chat_id=chat_id,
            role=role,
            content=content,
            metadata=metadata
        )
    
    async def save_message(
        self,
        chat_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None
    ) -> None:
        await self.conversation.add_message(
            chat_id=chat_id,
            role=role,
            content=content,
            metadata=metadata
        )
    
    async def save_memory(
        self,
        content: str,
        metadata: Optional[dict] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
        user_id: Optional[str] = None,
        memory_type: MemoryType = MemoryType.SEMANTIC
    ) -> Memory:
        full_metadata = metadata or {}
        if user_id:
            full_metadata["user_id"] = user_id
        
        return await self.semantic.add_memory(
            content=content,
            metadata=full_metadata,
            importance=importance,
            memory_type=memory_type
        )
    
    async def save_to_daily_log(
        self,
        content: str,
        tags: Optional[list[str]] = None,
        category: Optional[str] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM
    ) -> Optional[MarkdownMemoryEntry]:
        if not self.markdown_store:
            return None
        
        return await self.markdown_store.append_to_daily_log(
            content=content,
            tags=tags,
            category=category,
            importance=importance
        )
    
    async def save_to_long_term(
        self,
        content: str,
        category: Optional[str] = None
    ) -> bool:
        if not self.markdown_store:
            return False
        
        await self.markdown_store.append_to_long_term(
            content=content,
            category=category
        )
        return True
    
    async def search_memories(
        self,
        query: str,
        user_id: Optional[str] = None,
        limit: int = 5
    ) -> list[Memory]:
        where = None
        if user_id:
            where = {"user_id": user_id}
        
        return await self.semantic.search_all(
            query=query,
            limit=limit
        )
    
    def set_working_memory(
        self,
        key: str,
        value: Any,
        user_id: Optional[str] = None,
        ttl: Optional[int] = None
    ) -> None:
        self.working.set(key, value, ttl=ttl, user_id=user_id)
    
    def get_working_memory(
        self,
        key: str,
        user_id: Optional[str] = None
    ) -> Optional[Any]:
        return self.working.get(key, user_id=user_id)
    
    def set_preference(
        self,
        user_id: str,
        key: str,
        value: Any
    ) -> None:
        self.working.set_preference(user_id, key, value)
    
    def get_preference(
        self,
        user_id: str,
        key: str,
        default: Any = None
    ) -> Any:
        return self.working.get_preference(user_id, key, default)
    
    async def clear_session(self, chat_id: str) -> None:
        await self.conversation.clear_history(chat_id)
        self.working.clear_user(chat_id)
    
    async def trigger_memory_flush(
        self,
        chat_id: str,
        llm_gateway
    ) -> Optional[str]:
        if not self.flush_config.enabled:
            return None
        
        if self._compaction_triggered.get(chat_id, False):
            return None
        
        self._compaction_triggered[chat_id] = True
        
        extraction_prompt = f"""{self.flush_config.system_prompt}

{self.flush_config.prompt}

当前会话上下文：
- 用户ID: {chat_id}
- 时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}

请分析最近的对话，提取值得记住的信息：
1. 用户偏好和习惯
2. 重要的事实和决策
3. 需要跟进的事项

格式要求：
- 每条记忆一行
- 使用简洁的语言
- 如果没有重要信息，回复 NO_REPLY"""

        try:
            response = await llm_gateway.chat([
                {"role": "user", "content": extraction_prompt}
            ], use_tools=False)
            
            extracted = response.content.strip()
            
            if extracted == "NO_REPLY" or not extracted:
                log_info("MemoryManager", "Memory flush: no memories to store", {
                    "chat_id": chat_id
                })
                return None
            
            memories = [line.strip() for line in extracted.split('\n') if line.strip()]
            
            for memory in memories:
                if memory.startswith("- "):
                    memory = memory[2:]
                
                if len(memory) > 10:
                    await self.save_to_daily_log(
                        content=memory,
                        category="auto_extracted",
                        importance=MemoryImportance.MEDIUM
                    )
            
            if self.markdown_store:
                await self.semantic.index_markdown_files(self.workspace_dir)
            
            log_info("MemoryManager", "Memory flush completed", {
                "chat_id": chat_id,
                "memories_saved": len(memories)
            })
            
            return extracted
            
        except Exception as e:
            log_error("MemoryManager", "Memory flush failed", {
                "chat_id": chat_id,
                "error": str(e)
            })
            return None
        finally:
            self._compaction_triggered[chat_id] = False
    
    async def extract_and_save_important_info(
        self,
        chat_id: str,
        content: str,
        llm_gateway
    ) -> Optional[Memory]:
        extraction_prompt = f"""分析以下对话内容，提取值得记住的重要信息（如用户偏好、重要事实、约定等）。
如果没有重要信息需要记住，请回复"无"。

对话内容：
{content}

请用一句话总结需要记住的信息："""

        response = await llm_gateway.chat([
            {"role": "user", "content": extraction_prompt}
        ], use_tools=False)
        
        extracted = response.content.strip()
        
        if extracted == "无" or not extracted:
            return None
        
        memory = await self.save_memory(
            content=extracted,
            user_id=chat_id,
            importance=MemoryImportance.MEDIUM
        )
        
        if self.markdown_store:
            await self.save_to_daily_log(
                content=extracted,
                category="important",
                importance=MemoryImportance.HIGH
            )
        
        return memory
    
    async def index_markdown_memories(self) -> None:
        if self.markdown_store:
            await self.semantic.index_markdown_files(self.workspace_dir)
    
    async def get_memory_stats(self) -> dict:
        stats = {
            "semantic_count": await self.semantic.count(),
            "markdown_count": await self.semantic.count_markdown() if self.enable_markdown_memory else 0
        }
        
        if self.markdown_store:
            stats["markdown_stats"] = await self.markdown_store.get_memory_stats()
        
        return stats


__all__ = ["MemoryManager"]
