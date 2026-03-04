from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
import aiofiles
import os

from .types import MarkdownMemoryEntry, MemoryImportance
from ..utils.logger import log_info, log_error


class MarkdownMemoryStore:
    def __init__(
        self,
        workspace_dir: str,
        user_id: Optional[str] = None
    ):
        self.workspace_dir = Path(workspace_dir)
        self.user_id = user_id
        
        self.memory_dir = self.workspace_dir / "memory"
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        
        self.long_term_file = self.workspace_dir / "MEMORY.md"
        
        self._cache: dict[str, list[MarkdownMemoryEntry]] = {}
        self._long_term_cache: Optional[list[str]] = None
        
        log_info("MarkdownMemory", "Initialized", {
            "workspace": str(self.workspace_dir),
            "memory_dir": str(self.memory_dir)
        })
    
    def _get_daily_file(self, date: Optional[datetime] = None) -> Path:
        date = date or datetime.now()
        filename = date.strftime("%Y-%m-%d.md")
        return self.memory_dir / filename
    
    async def append_to_daily_log(
        self,
        content: str,
        tags: Optional[list[str]] = None,
        category: Optional[str] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
        source: Optional[str] = None,
        date: Optional[datetime] = None
    ) -> MarkdownMemoryEntry:
        entry = MarkdownMemoryEntry(
            content=content,
            timestamp=datetime.now(),
            tags=tags or [],
            category=category,
            importance=importance,
            source=source
        )
        
        daily_file = self._get_daily_file(date)
        
        if not daily_file.exists():
            await self._create_daily_file(daily_file, date or datetime.now())
        
        async with aiofiles.open(daily_file, mode='a', encoding='utf-8') as f:
            await f.write(entry.to_markdown())
        
        cache_key = daily_file.name
        if cache_key in self._cache:
            self._cache[cache_key].append(entry)
        
        log_info("MarkdownMemory", "Appended to daily log", {
            "file": daily_file.name,
            "content_preview": content[:50]
        })
        
        return entry
    
    async def _create_daily_file(self, filepath: Path, date: datetime) -> None:
        header = f"# {date.strftime('%Y年%m月%d日')} 日志\n\n"
        async with aiofiles.open(filepath, mode='w', encoding='utf-8') as f:
            await f.write(header)
    
    async def read_daily_log(
        self,
        date: Optional[datetime] = None
    ) -> list[MarkdownMemoryEntry]:
        date = date or datetime.now()
        daily_file = self._get_daily_file(date)
        cache_key = daily_file.name
        
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        if not daily_file.exists():
            return []
        
        entries = []
        async with aiofiles.open(daily_file, mode='r', encoding='utf-8') as f:
            content = await f.read()
            for line in content.split('\n'):
                entry = MarkdownMemoryEntry.from_markdown_line(line, date)
                if entry:
                    entries.append(entry)
        
        self._cache[cache_key] = entries
        return entries
    
    async def read_recent_daily_logs(
        self,
        days: int = 2
    ) -> list[MarkdownMemoryEntry]:
        all_entries = []
        today = datetime.now()
        
        for i in range(days):
            date = today - timedelta(days=i)
            entries = await self.read_daily_log(date)
            all_entries.extend(entries)
        
        all_entries.sort(key=lambda x: x.timestamp, reverse=True)
        return all_entries
    
    async def append_to_long_term(
        self,
        content: str,
        category: Optional[str] = None
    ) -> None:
        if not self.long_term_file.exists():
            await self._create_long_term_file()
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        category_str = f"[{category}] " if category else ""
        line = f"- {timestamp} {category_str}{content}\n"
        
        async with aiofiles.open(self.long_term_file, mode='a', encoding='utf-8') as f:
            await f.write(line)
        
        if self._long_term_cache is not None:
            self._long_term_cache.append(f"{category_str}{content}")
        
        log_info("MarkdownMemory", "Appended to long-term memory", {
            "content_preview": content[:50]
        })
    
    async def _create_long_term_file(self) -> None:
        header = "# 长期记忆\n\n这里存储重要的决策、偏好和持久性事实。\n\n"
        async with aiofiles.open(self.long_term_file, mode='w', encoding='utf-8') as f:
            await f.write(header)
    
    async def read_long_term_memory(self) -> list[str]:
        if self._long_term_cache is not None:
            return self._long_term_cache
        
        if not self.long_term_file.exists():
            return []
        
        memories = []
        async with aiofiles.open(self.long_term_file, mode='r', encoding='utf-8') as f:
            content = await f.read()
            for line in content.split('\n'):
                line = line.strip()
                if line.startswith("- "):
                    memories.append(line[2:])
        
        self._long_term_cache = memories
        return memories
    
    async def search_in_memories(
        self,
        query: str,
        include_daily: bool = True,
        include_long_term: bool = True,
        days: int = 7
    ) -> list[tuple[str, float, str]]:
        results = []
        query_lower = query.lower()
        
        if include_daily:
            today = datetime.now()
            for i in range(days):
                date = today - timedelta(days=i)
                entries = await self.read_daily_log(date)
                for entry in entries:
                    if query_lower in entry.content.lower():
                        score = self._calculate_relevance(query_lower, entry.content.lower())
                        source = f"daily:{date.strftime('%Y-%m-%d')}"
                        results.append((entry.content, score, source))
        
        if include_long_term:
            long_term = await self.read_long_term_memory()
            for memory in long_term:
                if query_lower in memory.lower():
                    score = self._calculate_relevance(query_lower, memory.lower())
                    results.append((memory, score, "long_term"))
        
        results.sort(key=lambda x: x[1], reverse=True)
        return results
    
    def _calculate_relevance(self, query: str, content: str) -> float:
        query_words = set(query.split())
        content_words = set(content.split())
        
        if not query_words:
            return 0.0
        
        intersection = query_words & content_words
        return len(intersection) / len(query_words)
    
    def clear_cache(self) -> None:
        self._cache.clear()
        self._long_term_cache = None
    
    async def get_memory_stats(self) -> dict:
        daily_files = list(self.memory_dir.glob("*.md"))
        total_daily_entries = 0
        
        for f in daily_files:
            entries = await self.read_daily_log(
                datetime.strptime(f.stem, "%Y-%m-%d")
            )
            total_daily_entries += len(entries)
        
        long_term = await self.read_long_term_memory()
        
        return {
            "daily_files": len(daily_files),
            "total_daily_entries": total_daily_entries,
            "long_term_entries": len(long_term)
        }


__all__ = ["MarkdownMemoryStore"]
