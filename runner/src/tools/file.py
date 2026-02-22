from pathlib import Path
from typing import Optional
from .base import BaseTool
from .schema import ToolSchema, ToolResult, ToolParameter, ToolCategory


class FileReadTool(BaseTool):
    def __init__(self, workspace: str, allowed_paths: Optional[list[str]] = None):
        self.workspace = Path(workspace).expanduser().resolve()
        self.allowed_paths = allowed_paths or []
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="file_read",
            description="读取文件内容。参数: path - 文件路径（相对于工作区）",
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
                    error=f"文件不存在: {path} (完整路径: {full_path})"
                )
            
            if not full_path.is_file():
                return ToolResult(
                    success=False,
                    output="",
                    error=f"不是文件: {path}"
                )
            
            content = full_path.read_text(encoding="utf-8")
            return ToolResult(
                success=True,
                output=f"文件读取成功: {path}\n路径: {full_path}\n大小: {len(content)} 字节\n\n{content[:2000]}{'...' if len(content) > 2000 else ''}",
                data={"path": str(full_path), "size": len(content)}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"读取文件失败: {str(e)}"
            )
    
    def _resolve_path(self, path: str) -> Path:
        path = path.strip()
        if path.startswith("/") or (len(path) > 1 and path[1] == ":"):
            full_path = Path(path).resolve()
        else:
            full_path = (self.workspace / path).resolve()
        
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError(f"路径超出工作区范围: {full_path} (工作区: {self.workspace})")
        return full_path


class FileWriteTool(BaseTool):
    def __init__(self, workspace: str):
        self.workspace = Path(workspace).expanduser().resolve()
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="file_write",
            description="写入文件内容。参数: path - 文件路径, content - 要写入的内容",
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
            
            if not full_path.exists():
                return ToolResult(
                    success=False,
                    output="",
                    error=f"文件写入后验证失败: {full_path}"
                )
            
            actual_size = full_path.stat().st_size
            
            return ToolResult(
                success=True,
                output=f"文件写入成功!\n路径: {full_path}\n大小: {actual_size} 字节\n工作区: {self.workspace}",
                data={"path": str(full_path), "size": actual_size, "workspace": str(self.workspace)}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"写入文件失败: {str(e)}"
            )
    
    def _resolve_path(self, path: str) -> Path:
        path = path.strip()
        if path.startswith("/") or (len(path) > 1 and path[1] == ":"):
            full_path = Path(path).resolve()
        else:
            full_path = (self.workspace / path).resolve()
        
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError(f"路径超出工作区范围: {full_path} (工作区: {self.workspace})")
        return full_path


class FileListTool(BaseTool):
    def __init__(self, workspace: str):
        self.workspace = Path(workspace).expanduser().resolve()
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="file_list",
            description="列出目录内容。参数: path - 目录路径（可选，默认为工作区根目录）",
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
                    error=f"目录不存在: {path} (完整路径: {full_path})"
                )
            
            if not full_path.is_dir():
                return ToolResult(
                    success=False,
                    output="",
                    error=f"不是目录: {path}"
                )
            
            items = []
            for item in sorted(full_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                try:
                    size = item.stat().st_size if item.is_file() else None
                    items.append({
                        "name": item.name,
                        "type": "directory" if item.is_dir() else "file",
                        "size": size
                    })
                except Exception:
                    items.append({
                        "name": item.name,
                        "type": "unknown",
                        "size": None
                    })
            
            output_lines = [f"目录: {full_path}", f"工作区: {self.workspace}", ""]
            for i in items:
                prefix = "[DIR] " if i['type'] == 'directory' else "[FILE]"
                size_str = f" ({i['size']} bytes)" if i['size'] is not None else ""
                output_lines.append(f"{prefix} {i['name']}{size_str}")
            
            output_lines.append(f"\n共 {len(items)} 个项目 ({sum(1 for i in items if i['type'] == 'directory')} 目录, {sum(1 for i in items if i['type'] == 'file')} 文件)")
            
            return ToolResult(
                success=True,
                output="\n".join(output_lines),
                data={"items": items, "count": len(items), "path": str(full_path)}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"列出目录失败: {str(e)}"
            )
    
    def _resolve_path(self, path: str) -> Path:
        path = path.strip()
        if not path or path == ".":
            return self.workspace
        if path.startswith("/") or (len(path) > 1 and path[1] == ":"):
            full_path = Path(path).resolve()
        else:
            full_path = (self.workspace / path).resolve()
        
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError(f"路径超出工作区范围: {full_path} (工作区: {self.workspace})")
        return full_path


__all__ = ["FileReadTool", "FileWriteTool", "FileListTool"]
