from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime
from enum import Enum
from pathlib import Path
import re


class MemoryType(Enum):
    CONVERSATION = "conversation"
    SEMANTIC = "semantic"
    WORKING = "working"
    DAILY_LOG = "daily_log"
    LONG_TERM = "long_term"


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
    source: Optional[str] = None
    memory_type: MemoryType = MemoryType.SEMANTIC
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "importance": self.importance.value,
            "created_at": self.created_at.isoformat(),
            "last_accessed": self.last_accessed.isoformat(),
            "access_count": self.access_count,
            "source": self.source,
            "memory_type": self.memory_type.value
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
class MarkdownMemoryEntry:
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    tags: list[str] = field(default_factory=list)
    category: Optional[str] = None
    importance: MemoryImportance = MemoryImportance.MEDIUM
    source: Optional[str] = None
    
    def to_markdown(self) -> str:
        timestamp_str = self.timestamp.strftime("%H:%M")
        tag_str = " ".join(f"#{tag}" for tag in self.tags) if self.tags else ""
        category_str = f"[{self.category}] " if self.category else ""
        importance_marker = "!" if self.importance == MemoryImportance.HIGH else ""
        
        return f"- {timestamp_str} {importance_marker}{category_str}{self.content} {tag_str}\n"
    
    @classmethod
    def from_markdown_line(cls, line: str, date: datetime) -> Optional["MarkdownMemoryEntry"]:
        line = line.strip()
        if not line or not line.startswith("-"):
            return None
        
        line = line[1:].strip()
        
        time_match = re.match(r'^(\d{1,2}:\d{2})\s*', line)
        timestamp = date
        if time_match:
            time_str = time_match.group(1)
            hour, minute = map(int, time_str.split(":"))
            timestamp = date.replace(hour=hour, minute=minute, second=0, microsecond=0)
            line = line[time_match.end():]
        
        importance = MemoryImportance.MEDIUM
        if line.startswith("!"):
            importance = MemoryImportance.HIGH
            line = line[1:].strip()
        
        category = None
        cat_match = re.match(r'^\[([^\]]+)\]\s*', line)
        if cat_match:
            category = cat_match.group(1)
            line = line[cat_match.end():]
        
        tags = re.findall(r'#(\w+)', line)
        content = re.sub(r'#\w+', '', line).strip()
        
        return cls(
            content=content,
            timestamp=timestamp,
            tags=tags,
            category=category,
            importance=importance
        )


@dataclass
class MemoryContext:
    conversation_history: list[Message] = field(default_factory=list)
    relevant_memories: list[Memory] = field(default_factory=list)
    working_memory: dict[str, Any] = field(default_factory=dict)
    user_preferences: dict = field(default_factory=dict)
    daily_memories: list[MarkdownMemoryEntry] = field(default_factory=list)
    long_term_memories: list[str] = field(default_factory=list)
    
    def to_prompt_context(self) -> str:
        parts = []
        
        if self.long_term_memories:
            parts.append("## 长期记忆")
            for mem in self.long_term_memories[:10]:
                parts.append(f"  - {mem}")
        
        if self.daily_memories:
            parts.append("## 今日记忆")
            for mem in self.daily_memories[:10]:
                parts.append(f"  - {mem.content}")
        
        if self.relevant_memories:
            parts.append("## 相关记忆")
            for mem in self.relevant_memories[:5]:
                parts.append(f"  - {mem.content}")
        
        if self.working_memory:
            parts.append("## 当前上下文")
            for key, value in self.working_memory.items():
                parts.append(f"  {key}: {value}")
        
        if self.user_preferences:
            parts.append("## 用户偏好")
            for key, value in self.user_preferences.items():
                parts.append(f"  {key}: {value}")
        
        return "\n".join(parts)


@dataclass
class MemoryFlushConfig:
    enabled: bool = True
    soft_threshold_tokens: int = 4000
    system_prompt: str = "Session nearing compaction. Store durable memories now."
    prompt: str = "Write any lasting notes to memory/YYYY-MM-DD.md; reply with NO_REPLY if nothing to store."


@dataclass
class MemorySearchConfig:
    provider: str = "auto"
    model: str = "text-embedding-3-small"
    extra_paths: list[str] = field(default_factory=list)
    fallback: str = "none"


__all__ = [
    "MemoryType",
    "MemoryImportance",
    "Message",
    "Memory",
    "WorkingMemory",
    "MarkdownMemoryEntry",
    "MemoryContext",
    "MemoryFlushConfig",
    "MemorySearchConfig",
]
