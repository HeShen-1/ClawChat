from typing import AsyncIterator, Optional, Callable, Awaitable, Any
from .types import ToolDefinition, LLMResponse, Message, ToolCall
from .providers.base import BaseProvider


class LLMGateway:
    def __init__(self, provider: BaseProvider):
        self._provider = provider
        self._tools: dict[str, ToolDefinition] = {}
    
    @property
    def provider_name(self) -> str:
        return self._provider.PROVIDER_NAME
    
    @property
    def model(self) -> str:
        return self._provider.model
    
    def register_tool(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool
    
    def register_tools(self, tools: list[ToolDefinition]) -> None:
        for tool in tools:
            self._tools[tool.name] = tool
    
    def unregister_tool(self, name: str) -> bool:
        if name in self._tools:
            del self._tools[name]
            return True
        return False
    
    def get_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())
    
    def clear_tools(self) -> None:
        self._tools.clear()
    
    async def chat(
        self, 
        messages: list,
        use_tools: bool = True,
        **kwargs
    ) -> LLMResponse:
        tools = kwargs.pop("tools", None)
        if tools is None and use_tools and self._tools and self._provider.supports_tools():
            tools = self.get_tools()
        
        normalized_messages = self._provider._normalize_messages(messages)
        return await self._provider.chat(normalized_messages, tools, **kwargs)
    
    async def chat_stream(
        self, 
        messages: list,
        use_tools: bool = True,
        **kwargs
    ) -> AsyncIterator[LLMResponse]:
        if not self._provider.supports_streaming():
            response = await self.chat(messages, use_tools, **kwargs)
            yield response
            return
        
        tools = kwargs.pop("tools", None)
        if tools is None and use_tools and self._tools and self._provider.supports_tools():
            tools = self.get_tools()
        
        normalized_messages = self._provider._normalize_messages(messages)
        async for chunk in self._provider.chat_stream(normalized_messages, tools, **kwargs):
            yield chunk
    
    async def chat_with_tool_execution(
        self,
        messages: list,
        tool_executor: Callable[[str, dict], Awaitable[Any]],
        max_iterations: int = 5,
        **kwargs
    ) -> LLMResponse:
        iteration = 0
        current_messages = list(messages)
        last_response = None
        
        while iteration < max_iterations:
            response = await self.chat(current_messages, **kwargs)
            last_response = response
            
            if not response.tool_calls:
                return response
            
            for tool_call in response.tool_calls:
                try:
                    tool_result = await tool_executor(tool_call.name, tool_call.arguments)
                except Exception as e:
                    tool_result = f"Error executing {tool_call.name}: {str(e)}"
                
                current_messages.append({
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{
                        "id": tool_call.id,
                        "type": "function",
                        "function": {
                            "name": tool_call.name,
                            "arguments": str(tool_call.arguments)
                        }
                    }]
                })
                
                current_messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(tool_result)
                })
            
            iteration += 1
        
        return last_response or LLMResponse(
            content="Max tool iterations reached",
            finish_reason=None
        )
    
    async def chat_stream_with_tool_execution(
        self,
        messages: list,
        tool_executor: Callable[[str, dict], Awaitable[Any]],
        max_iterations: int = 5,
        **kwargs
    ) -> AsyncIterator[LLMResponse]:
        iteration = 0
        current_messages = list(messages)
        
        while iteration < max_iterations:
            has_tool_calls = False
            accumulated_content = ""
            last_tool_calls = []
            
            async for chunk in self.chat_stream(current_messages, **kwargs):
                if chunk.tool_calls:
                    last_tool_calls = chunk.tool_calls
                    has_tool_calls = True
                
                if chunk.content:
                    accumulated_content += chunk.content
                    yield chunk
            
            if not has_tool_calls:
                return
            
            if accumulated_content:
                current_messages.append({
                    "role": "assistant",
                    "content": accumulated_content,
                    "tool_calls": [{
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": str(tc.arguments)
                        }
                    } for tc in last_tool_calls]
                })
            else:
                current_messages.append({
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": str(tc.arguments)
                        }
                    } for tc in last_tool_calls]
                })
            
            for tool_call in last_tool_calls:
                try:
                    tool_result = await tool_executor(tool_call.name, tool_call.arguments)
                except Exception as e:
                    tool_result = f"Error executing {tool_call.name}: {str(e)}"
                
                current_messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(tool_result)
                })
            
            iteration += 1
        
        yield LLMResponse(content="Max tool iterations reached", finish_reason=None)


__all__ = ["LLMGateway"]
