from pathlib import Path
from typing import Optional
from .base import BaseTool
from .schema import ToolSchema, ToolResult, ToolParameter, ToolCategory


class FileReadTool(BaseTool):
    def __init__(self, workspace: str, allowed_paths: Optional[list[str]] = None):
        self.workspace = Path(workspace).expanduser()
        self.allowed_paths = allowed_paths or []
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="file_read",
            description="读取文件内容",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="文件路径（相对于工作区）"
                )
            ],
            category=ToolCategory.FILE
        )
    
    async def execute(self, path: str) -> ToolResult:
        try:
            full_path = self._resolve_path(path)
            
            if not full_path.exists():
                return ToolResult(
                    success=False,
                    output="",
                    error=f"File not found: {path}"
                )
            
            content = full_path.read_text(encoding="utf-8")
            return ToolResult(
                success=True,
                output=content,
                data={"path": str(full_path), "size": len(content)}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=str(e)
            )
    
    def _resolve_path(self, path: str) -> Path:
        full_path = (self.workspace / path).resolve()
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError("Path outside workspace")
        return full_path


class FileWriteTool(BaseTool):
    def __init__(self, workspace: str):
        self.workspace = Path(workspace).expanduser()
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="file_write",
            description="写入文件内容",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="文件路径（相对于工作区）"
                ),
                ToolParameter(
                    name="content",
                    type="string",
                    description="要写入的内容"
                )
            ],
            category=ToolCategory.FILE,
            dangerous=True
        )
    
    async def execute(self, path: str, content: str) -> ToolResult:
        try:
            full_path = self._resolve_path(path)
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")
            
            return ToolResult(
                success=True,
                output=f"File written: {path}",
                data={"path": str(full_path), "size": len(content)}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=str(e)
            )
    
    def _resolve_path(self, path: str) -> Path:
        full_path = (self.workspace / path).resolve()
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError("Path outside workspace")
        return full_path


class FileListTool(BaseTool):
    def __init__(self, workspace: str):
        self.workspace = Path(workspace).expanduser()
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="file_list",
            description="列出目录内容",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="目录路径（相对于工作区，默认为根目录）",
                    required=False,
                    default="."
                )
            ],
            category=ToolCategory.FILE
        )
    
    async def execute(self, path: str = ".") -> ToolResult:
        try:
            full_path = self._resolve_path(path)
            
            if not full_path.exists():
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Directory not found: {path}"
                )
            
            if not full_path.is_dir():
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Not a directory: {path}"
                )
            
            items = []
            for item in full_path.iterdir():
                items.append({
                    "name": item.name,
                    "type": "directory" if item.is_dir() else "file",
                    "size": item.stat().st_size if item.is_file() else None
                })
            
            output = "\n".join([
                f"{'[DIR]' if i['type'] == 'directory' else '[FILE]'} {i['name']}"
                for i in items
            ])
            
            return ToolResult(
                success=True,
                output=output,
                data={"items": items, "count": len(items)}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=str(e)
            )
    
    def _resolve_path(self, path: str) -> Path:
        full_path = (self.workspace / path).resolve()
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError("Path outside workspace")
        return full_path


__all__ = ["FileReadTool", "FileWriteTool", "FileListTool"]
