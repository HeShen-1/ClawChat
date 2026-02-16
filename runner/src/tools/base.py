from abc import ABC, abstractmethod
from typing import Optional
from .schema import ToolSchema, ToolResult


class BaseTool(ABC):
    @property
    @abstractmethod
    def schema(self) -> ToolSchema:
        pass
    
    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        pass
    
    def validate_arguments(self, arguments: dict) -> tuple[bool, Optional[str]]:
        for param in self.schema.parameters:
            if param.required and param.name not in arguments:
                return False, f"Missing required parameter: {param.name}"
            
            if param.name in arguments and param.enum:
                if arguments[param.name] not in param.enum:
                    return False, f"Invalid value for {param.name}. Must be one of: {param.enum}"
        
        return True, None
    
    @property
    def name(self) -> str:
        return self.schema.name
    
    @property
    def dangerous(self) -> bool:
        return self.schema.dangerous
    
    @property
    def requires_confirmation(self) -> bool:
        return self.schema.requires_confirmation


__all__ = ["BaseTool"]
