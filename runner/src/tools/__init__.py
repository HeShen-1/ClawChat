from .file import FileTool
from .bash import BashTool
from .amap import AmapTool
from .internet_cafe import InternetCafeTool

class ToolRegistry:
    def __init__(self, config: dict, amap_api_key: str = None):
        self.tools = {
            "file": FileTool(config["workspace"]),
            "bash": BashTool(
                config.get("allowed", []),
                config.get("forbidden", []),
                config.get("timeout", 30000)
            )
        }
        
        if amap_api_key:
            self.tools["amap"] = AmapTool(amap_api_key)
            self.tools["internet_cafe"] = InternetCafeTool(amap_api_key)
    
    async def execute(self, tool_name: str, **kwargs) -> dict:
        tool = self.tools.get(tool_name)
        if not tool:
            return {"success": False, "error": f"Tool {tool_name} not found"}
        
        method = getattr(tool, kwargs.get("method", "execute"), None)
        if not method:
            return {"success": False, "error": f"Method not found"}
        
        return await method(**kwargs)

__all__ = ["ToolRegistry", "FileTool", "BashTool", "AmapTool", "InternetCafeTool"]