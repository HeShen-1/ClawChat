from dataclasses import dataclass, field
from typing import Any, Optional
from enum import Enum


class ToolCategory(Enum):
    FILE = "file"
    SYSTEM = "system"
    NETWORK = "network"
    LIFE_SERVICE = "life_service"
    CUSTOM = "custom"


@dataclass
class ToolParameter:
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None
    enum: Optional[list[str]] = None
    
    def to_json_schema(self) -> dict:
        schema = {
            "type": self.type,
            "description": self.description
        }
        if self.enum:
            schema["enum"] = self.enum
        return schema


@dataclass
class ToolSchema:
    name: str
    description: str
    parameters: list[ToolParameter]
    category: ToolCategory = ToolCategory.CUSTOM
    dangerous: bool = False
    requires_confirmation: bool = False
    
    def to_tool_definition(self) -> "ToolDefinition":
        from llm.types import ToolDefinition
        
        properties = {}
        required = []
        
        for param in self.parameters:
            properties[param.name] = param.to_json_schema()
            if param.required:
                required.append(param.name)
        
        return ToolDefinition(
            name=self.name,
            description=self.description,
            parameters={
                "type": "object",
                "properties": properties,
                "required": required
            }
        )


@dataclass
class ToolResult:
    success: bool
    output: str
    error: Optional[str] = None
    data: Any = None
    execution_time_ms: Optional[float] = None
    
    def to_string(self) -> str:
        if self.success:
            return self.output
        return f"Error: {self.error}"


__all__ = [
    "ToolCategory",
    "ToolParameter",
    "ToolSchema",
    "ToolResult",
]
