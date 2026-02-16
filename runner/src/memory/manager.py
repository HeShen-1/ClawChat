from typing import Optional, Any
from pathlib import Path

from .types import Memory, MemoryContext, MemoryImportance
from .conversation import ConversationMemory
from .semantic import SemanticMemory
from .working import WorkingMemoryStore


class MemoryManager:
    def __init__(
        self,
        data_dir: str,
        embedding_model: str = "text-embedding-3-small",
        embedding_provider: str = "openai",
        openai_api_key: Optional[str] = None,
        chroma_persist_dir: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
        conversation_max_messages: int = 100,
        semantic_top_k: int = 5,
        working_memory_ttl: int = 3600
    ):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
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
            embedding_base_url=embedding_base_url
        )
        
        self.working = WorkingMemoryStore(default_ttl=working_memory_ttl)
        self.semantic_top_k = semantic_top_k
    
    async def get_context(
        self,
        chat_id: str,
        query: Optional[str] = None,
        include_semantic: bool = True,
        semantic_limit: Optional[int] = None
    ) -> MemoryContext:
        conversation_history = await self.conversation.get_history(chat_id)
        
        relevant_memories = []
        if include_semantic and query:
            relevant_memories = await self.semantic.search(
                query=query,
                limit=semantic_limit or self.semantic_top_k
            )
        
        working_memory = self.working.get_all(user_id=chat_id)
        user_preferences = self.working.get_all_preferences(chat_id)
        
        return MemoryContext(
            conversation_history=conversation_history,
            relevant_memories=relevant_memories,
            working_memory=working_memory,
            user_preferences=user_preferences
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
        user_id: Optional[str] = None
    ) -> Memory:
        full_metadata = metadata or {}
        if user_id:
            full_metadata["user_id"] = user_id
        
        return await self.semantic.add_memory(
            content=content,
            metadata=full_metadata,
            importance=importance
        )
    
    async def search_memories(
        self,
        query: str,
        user_id: Optional[str] = None,
        limit: int = 5
    ) -> list[Memory]:
        where = None
        if user_id:
            where = {"user_id": user_id}
        
        return await self.semantic.search(
            query=query,
            limit=limit,
            where=where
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
        
        return await self.save_memory(
            content=extracted,
            user_id=chat_id,
            importance=MemoryImportance.MEDIUM
        )


__all__ = ["MemoryManager"]
