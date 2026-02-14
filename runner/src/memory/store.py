from pathlib import Path
from datetime import datetime, timedelta
from typing import Any

class MemoryStore:
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir).expanduser()
        self.memories_dir = self.data_dir / "memories"
        self.conversations_dir = self.data_dir / "conversations"
        
        self.memories_dir.mkdir(parents=True, exist_ok=True)
        self.conversations_dir.mkdir(parents=True, exist_ok=True)
    
    async def load_context(self, chat_id: str) -> list[str]:
        context = []
        
        today = datetime.now().strftime("%Y-%m-%d")
        today_file = self.memories_dir / f"{today}.md"
        if today_file.exists():
            context.append(today_file.read_text(encoding="utf-8"))
        
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        yesterday_file = self.memories_dir / f"{yesterday}.md"
        if yesterday_file.exists():
            context.append(yesterday_file.read_text(encoding="utf-8"))
        
        conv_file = self.conversations_dir / f"{chat_id}.jsonl"
        if conv_file.exists():
            history = self._load_history(conv_file)
            context.append(history)
        
        return context
    
    def _load_history(self, file: Path, limit: int = 10) -> str:
        lines = file.read_text(encoding="utf-8").splitlines()
        recent = lines[-limit:] if len(lines) > limit else lines
        
        history = []
        for line in recent:
            try:
                data = eval(line)
                history.append(f"User: {data.get('user', '')}")
                history.append(f"Assistant: {data.get('assistant', '')}")
            except:
                pass
        
        return "\n".join(history)
    
    async def save_message(self, chat_id: str, role: str, content: str):
        conv_file = self.conversations_dir / f"{chat_id}.jsonl"
        with open(conv_file, "a", encoding="utf-8") as f:
            f.write(f'{{"role": "{role}", "content": "{content}", "timestamp": {datetime.now().timestamp()}}}\n')
