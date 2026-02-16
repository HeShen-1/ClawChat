from datetime import datetime
from typing import Any, Optional
from .types import WorkingMemory


class WorkingMemoryStore:
    def __init__(self, default_ttl: Optional[int] = None):
        self._store: dict[str, WorkingMemory] = {}
        self._user_preferences: dict[str, dict] = {}
        self._default_ttl = default_ttl
    
    def set(
        self, 
        key: str, 
        value: Any, 
        ttl: Optional[int] = None,
        user_id: Optional[str] = None
    ) -> None:
        full_key = f"{user_id}:{key}" if user_id else key
        
        self._store[full_key] = WorkingMemory(
            key=full_key,
            value=value,
            ttl_seconds=ttl or self._default_ttl
        )
    
    def get(
        self, 
        key: str, 
        user_id: Optional[str] = None
    ) -> Optional[Any]:
        full_key = f"{user_id}:{key}" if user_id else key
        
        if full_key not in self._store:
            return None
        
        memory = self._store[full_key]
        
        if memory.is_expired():
            del self._store[full_key]
            return None
        
        return memory.value
    
    def delete(self, key: str, user_id: Optional[str] = None) -> bool:
        full_key = f"{user_id}:{key}" if user_id else key
        
        if full_key in self._store:
            del self._store[full_key]
            return True
        
        return False
    
    def set_preference(
        self, 
        user_id: str, 
        key: str, 
        value: Any
    ) -> None:
        if user_id not in self._user_preferences:
            self._user_preferences[user_id] = {}
        
        self._user_preferences[user_id][key] = value
    
    def get_preference(
        self, 
        user_id: str, 
        key: str,
        default: Any = None
    ) -> Any:
        return self._user_preferences.get(user_id, {}).get(key, default)
    
    def get_all_preferences(self, user_id: str) -> dict:
        return self._user_preferences.get(user_id, {}).copy()
    
    def clear_user(self, user_id: str) -> None:
        keys_to_delete = [
            k for k in self._store 
            if k.startswith(f"{user_id}:")
        ]
        
        for key in keys_to_delete:
            del self._store[key]
        
        if user_id in self._user_preferences:
            del self._user_preferences[user_id]
    
    def cleanup_expired(self) -> int:
        expired_keys = [
            k for k, v in self._store.items() 
            if v.is_expired()
        ]
        
        for key in expired_keys:
            del self._store[key]
        
        return len(expired_keys)
    
    def get_all(self, user_id: Optional[str] = None) -> dict[str, Any]:
        if user_id:
            prefix = f"{user_id}:"
            return {
                k[len(prefix):]: v.value 
                for k, v in self._store.items() 
                if k.startswith(prefix) and not v.is_expired()
            }
        
        return {
            k: v.value 
            for k, v in self._store.items() 
            if not v.is_expired()
        }


__all__ = ["WorkingMemoryStore"]
