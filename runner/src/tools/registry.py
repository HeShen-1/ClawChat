from typing import Optional, Type
from .base import BaseTool
from .schema import ToolSchema, ToolResult, ToolCategory
from llm.types import ToolDefinition


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, BaseTool] = {}
        self._categories: dict[str, set[str]] = {}
    
    def register(self, tool: BaseTool) -> None:
        name = tool.name
        self._tools[name] = tool
        
        category = tool.schema.category.value
        if category not in self._categories:
            self._categories[category] = set()
        self._categories[category].add(name)
    
    def register_class(self, tool_class: Type[BaseTool], **kwargs) -> None:
        tool = tool_class(**kwargs)
        self.register(tool)
    
    def unregister(self, name: str) -> bool:
        if name not in self._tools:
            return False
        
        tool = self._tools[name]
        category = tool.schema.category.value
        
        del self._tools[name]
        if category in self._categories:
            self._categories[category].discard(name)
        
        return True
    
    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)
    
    def has(self, name: str) -> bool:
        return name in self._tools
    
    def list_all(self) -> list[str]:
        return list(self._tools.keys())
    
    def list_by_category(self, category: str) -> list[str]:
        return list(self._categories.get(category, set()))
    
    def get_schemas(self) -> list[ToolSchema]:
        return [tool.schema for tool in self._tools.values()]
    
    def get_tool_definitions(self) -> list[ToolDefinition]:
        return [tool.schema.to_tool_definition() for tool in self._tools.values()]
    
    def get_dangerous_tools(self) -> list[str]:
        return [name for name, tool in self._tools.items() if tool.dangerous]
    
    def get_tools_requiring_confirmation(self) -> list[str]:
        return [name for name, tool in self._tools.items() if tool.requires_confirmation]


__all__ = ["ToolRegistry"]
