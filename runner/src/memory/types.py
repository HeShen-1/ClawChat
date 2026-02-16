from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime
from enum import Enum


class MemoryType(Enum):
    CONVERSATION = "conversation"
    SEMANTIC = "semantic"
    WORKING = "working"


class MemoryImportance(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3


@dataclass
class Message:
    role: str
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        return cls(
            role=data["role"],
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            metadata=data.get("metadata", {})
        )


@dataclass
class Memory:
    id: str
    content: str
    embedding: Optional[list[float]] = None
    metadata: dict = field(default_factory=dict)
    importance: MemoryImportance = MemoryImportance.MEDIUM
    created_at: datetime = field(default_factory=datetime.now)
    last_accessed: datetime = field(default_factory=datetime.now)
    access_count: int = 0
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "importance": self.importance.value,
            "created_at": self.created_at.isoformat(),
            "last_accessed": self.last_accessed.isoformat(),
            "access_count": self.access_count
        }


@dataclass
class WorkingMemory:
    key: str
    value: Any
    ttl_seconds: Optional[int] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def is_expired(self) -> bool:
        if self.ttl_seconds is None:
            return False
        elapsed = (datetime.now() - self.created_at).total_seconds()
        return elapsed > self.ttl_seconds


@dataclass
class MemoryContext:
    conversation_history: list[Message] = field(default_factory=list)
    relevant_memories: list[Memory] = field(default_factory=list)
    working_memory: dict[str, Any] = field(default_factory=dict)
    user_preferences: dict = field(default_factory=dict)
    
    def to_prompt_context(self) -> str:
        parts = []
        
        if self.relevant_memories:
            parts.append("相关记忆:")
            for mem in self.relevant_memories[:5]:
                parts.append(f"  - {mem.content}")
        
        if self.working_memory:
            parts.append("当前上下文:")
            for key, value in self.working_memory.items():
                parts.append(f"  {key}: {value}")
        
        if self.user_preferences:
            parts.append("用户偏好:")
            for key, value in self.user_preferences.items():
                parts.append(f"  {key}: {value}")
        
        return "\n".join(parts)


__all__ = [
    "MemoryType",
    "MemoryImportance",
    "Message",
    "Memory",
    "WorkingMemory",
    "MemoryContext",
]
