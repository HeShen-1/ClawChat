import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Optional
from .types import Message


class ConversationMemory:
    def __init__(
        self, 
        data_dir: str,
        max_history_per_session: int = 20,
        max_sessions: int = 100
    ):
        self.data_dir = Path(data_dir)
        self.conversations_dir = self.data_dir / "conversations"
        self.conversations_dir.mkdir(parents=True, exist_ok=True)
        
        self.max_history_per_session = max_history_per_session
        self.max_sessions = max_sessions
        
        self._cache: dict[str, list[Message]] = {}
    
    async def add_message(
        self, 
        chat_id: str, 
        role: str, 
        content: str,
        metadata: Optional[dict] = None
    ) -> Message:
        message = Message(
            role=role,
            content=content,
            timestamp=datetime.now(),
            metadata=metadata or {}
        )
        
        if chat_id not in self._cache:
            self._cache[chat_id] = await self._load_history(chat_id)
        
        self._cache[chat_id].append(message)
        
        if len(self._cache[chat_id]) > self.max_history_per_session:
            self._cache[chat_id] = self._cache[chat_id][-self.max_history_per_session:]
        
        await self._save_message(chat_id, message)
        
        return message
    
    async def get_history(
        self, 
        chat_id: str, 
        limit: Optional[int] = None
    ) -> list[Message]:
        if chat_id not in self._cache:
            self._cache[chat_id] = await self._load_history(chat_id)
        
        history = self._cache[chat_id]
        
        if limit:
            return history[-limit:]
        
        return history
    
    async def get_recent_messages(
        self, 
        chat_id: str,
        limit: int = 10
    ) -> list[dict]:
        history = await self.get_history(chat_id, limit)
        return [msg.to_dict() for msg in history]
    
    async def clear_history(self, chat_id: str) -> None:
        if chat_id in self._cache:
            del self._cache[chat_id]
        
        file_path = self._get_conversation_file(chat_id)
        if file_path.exists():
            file_path.unlink()
    
    async def _load_history(self, chat_id: str) -> list[Message]:
        file_path = self._get_conversation_file(chat_id)
        
        if not file_path.exists():
            return []
        
        messages = []
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        data = json.loads(line)
                        messages.append(Message.from_dict(data))
                    except json.JSONDecodeError:
                        continue
        
        return messages
    
    async def _save_message(self, chat_id: str, message: Message) -> None:
        file_path = self._get_conversation_file(chat_id)
        
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(message.to_dict(), ensure_ascii=False) + "\n")
    
    def _get_conversation_file(self, chat_id: str) -> Path:
        safe_id = hashlib.md5(chat_id.encode()).hexdigest()
        return self.conversations_dir / f"{safe_id}.jsonl"


__all__ = ["ConversationMemory"]
