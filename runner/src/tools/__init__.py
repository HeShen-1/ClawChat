from .registry import ToolRegistry
from .executor import ToolExecutor
from .base import BaseTool
from .schema import (
    ToolSchema,
    ToolParameter,
    ToolResult,
    ToolCategory
)
from .file import FileReadTool, FileWriteTool, FileListTool
from .bash import BashTool


def create_default_registry(config: dict = None) -> ToolRegistry:
    config = config or {}
    from pathlib import Path
    
    registry = ToolRegistry()
    
    workspace = config.get("security", {}).get("file", {}).get(
        "workspace", 
        str(Path.home() / ".clawchat" / "workspace")
    )
    
    registry.register(FileReadTool(workspace))
    registry.register(FileWriteTool(workspace))
    registry.register(FileListTool(workspace))
    
    bash_config = config.get("security", {}).get("bash", {})
    registry.register(BashTool(
        allowed=bash_config.get("allowed", []),
        forbidden=bash_config.get("forbidden", []),
        timeout=bash_config.get("timeout", 30000)
    ))
    
    return registry


__all__ = [
    "ToolRegistry",
    "ToolExecutor",
    "BaseTool",
    "ToolSchema",
    "ToolParameter",
    "ToolResult",
    "ToolCategory",
    "FileReadTool",
    "FileWriteTool",
    "FileListTool",
    "BashTool",
    "create_default_registry",
]
