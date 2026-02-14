from pathlib import Path
from typing import Any

class FileTool:
    def __init__(self, workspace: str):
        self.workspace = Path(workspace).expanduser()
    
    async def read(self, path: str) -> dict[str, Any]:
        full_path = self._resolve_path(path)
        if not full_path.exists():
            return {"success": False, "error": "File not found"}
        
        content = full_path.read_text(encoding="utf-8")
        return {"success": True, "content": content}
    
    async def write(self, path: str, content: str) -> dict[str, Any]:
        full_path = self._resolve_path(path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")
        return {"success": True}
    
    def _resolve_path(self, path: str) -> Path:
        full_path = (self.workspace / path).resolve()
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError("Path outside workspace")
        return full_path
