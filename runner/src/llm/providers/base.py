from abc import ABC, abstractmethod
from typing import AsyncIterator, Optional
from ..types import ToolDefinition, LLMResponse, Message


class BaseProvider(ABC):
    PROVIDER_NAME: str = "base"
    SUPPORTS_TOOLS: bool = False
    SUPPORTS_STREAMING: bool = False
    
    def __init__(self, model: str, api_key: str, **kwargs):
        self.model = model
        self.api_key = api_key
        self.config = kwargs
    
    @abstractmethod
    async def chat(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]] = None,
        **kwargs
    ) -> LLMResponse:
        pass
    
    @abstractmethod
    async def chat_stream(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]] = None,
        **kwargs
    ) -> AsyncIterator[LLMResponse]:
        pass
    
    def supports_tools(self) -> bool:
        return self.SUPPORTS_TOOLS
    
    def supports_streaming(self) -> bool:
        return self.SUPPORTS_STREAMING
    
    def _normalize_messages(self, messages: list) -> list[dict]:
        result = []
        for msg in messages:
            if hasattr(msg, 'to_dict'):
                result.append(msg.to_dict())
            elif isinstance(msg, dict):
                result.append(msg)
            else:
                result.append({"role": "user", "content": str(msg)})
        return result


__all__ = ["BaseProvider"]
