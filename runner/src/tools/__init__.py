from .file import FileTool
from .bash import BashTool

class ToolRegistry:
    def __init__(self, config: dict):
        self.tools = {
            "file": FileTool(config["workspace"]),
            "bash": BashTool(
                config.get("allowed", []),
                config.get("forbidden", []),
                config.get("timeout", 30000)
            )
        }
    
    async def execute(self, tool_name: str, **kwargs) -> dict:
        tool = self.tools.get(tool_name)
        if not tool:
            return {"success": False, "error": f"Tool {tool_name} not found"}
        
        method = getattr(tool, kwargs.get("method", "execute"), None)
        if not method:
            return {"success": False, "error": f"Method not found"}
        
        return await method(**kwargs)

__all__ = ["ToolRegistry", "FileTool", "BashTool"]