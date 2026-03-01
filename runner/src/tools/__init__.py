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
from .tavily import TavilySearchTool, TavilyNewsTool
from ..utils import log_info


def create_default_registry(config: dict = None) -> ToolRegistry:
    config = config or {}
    from pathlib import Path
    import os
    
    registry = ToolRegistry()
    
    workspace = config.get("security", {}).get("file", {}).get(
        "workspace", 
        str(Path.home() / ".clawchat" / "workspace")
    )
    
    workspace_path = Path(workspace)
    if not workspace_path.is_absolute():
        workspace_path = Path.cwd() / workspace_path
    workspace_path = workspace_path.resolve()
    workspace_path.mkdir(parents=True, exist_ok=True)
    
    log_info("Tools", "Workspace initialized", {"workspace": str(workspace_path)})
    
    registry.register(FileReadTool(str(workspace_path)))
    registry.register(FileWriteTool(str(workspace_path)))
    registry.register(FileListTool(str(workspace_path)))
    
    bash_config = config.get("security", {}).get("bash", {})
    registry.register(BashTool(
        allowed=bash_config.get("allowed", []),
        forbidden=bash_config.get("forbidden", []),
        timeout=bash_config.get("timeout", 30000)
    ))
    
    tavily_config = config.get("services", {}).get("tavily", {})
    if tavily_config.get("enabled") and tavily_config.get("api_key"):
        registry.register(TavilySearchTool(tavily_config["api_key"]))
        registry.register(TavilyNewsTool(tavily_config["api_key"]))
        log_info("Tools", "Tavily tools registered")
    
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
    "TavilySearchTool",
    "TavilyNewsTool",
    "create_default_registry",
]
