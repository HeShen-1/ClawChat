import json
import aiohttp
from typing import AsyncIterator, Optional
from ..types import ToolDefinition, LLMResponse, ToolCall, FinishReason
from .base import BaseProvider


class AnthropicProvider(BaseProvider):
    PROVIDER_NAME = "anthropic"
    SUPPORTS_TOOLS = True
    SUPPORTS_STREAMING = True
    
    DEFAULT_ENDPOINT = "https://api.anthropic.com/v1/messages"
    
    def __init__(self, model: str, api_key: str, **kwargs):
        super().__init__(model, api_key, **kwargs)
        self.endpoint = kwargs.get("endpoint", self.DEFAULT_ENDPOINT)
    
    async def chat(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]] = None,
        **kwargs
    ) -> LLMResponse:
        system_msg, user_messages = self._extract_messages(messages)
        
        payload = {
            "model": self.model,
            "max_tokens": kwargs.get("max_tokens", self.config.get("max_tokens", 4096)),
            "system": system_msg,
            "messages": user_messages
        }
        
        if tools:
            payload["tools"] = [self._format_tool(t) for t in tools]
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.endpoint,
                headers=self._get_headers(),
                json=payload
            ) as resp:
                result = await resp.json()
                
                if resp.status != 200:
                    error_msg = result.get("error", {}).get("message", str(result))
                    return LLMResponse(
                        content=f"API Error: {error_msg}",
                        finish_reason=FinishReason.ERROR,
                        raw_response=result
                    )
                
                return self._parse_response(result)
    
    async def chat_stream(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]] = None,
        **kwargs
    ) -> AsyncIterator[LLMResponse]:
        system_msg, user_messages = self._extract_messages(messages)
        
        payload = {
            "model": self.model,
            "max_tokens": kwargs.get("max_tokens", self.config.get("max_tokens", 4096)),
            "system": system_msg,
            "messages": user_messages,
            "stream": True
        }
        
        if tools:
            payload["tools"] = [self._format_tool(t) for t in tools]
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.endpoint,
                headers=self._get_headers(),
                json=payload
            ) as resp:
                async for line in resp.content:
                    line = line.decode("utf-8").strip()
                    if not line:
                        continue
                    
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            chunk = self._parse_stream_event(data)
                            if chunk:
                                yield chunk
                        except json.JSONDecodeError:
                            continue
    
    def _get_headers(self) -> dict:
        return {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
    
    def _extract_messages(self, messages: list[dict]) -> tuple[str, list[dict]]:
        system_msg = ""
        user_messages = []
        
        for msg in messages:
            if msg.get("role") == "system":
                system_msg = msg.get("content", "")
            else:
                user_messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })
        
        return system_msg, user_messages
    
    def _format_tool(self, tool: ToolDefinition) -> dict:
        return {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.parameters
        }
    
    def _parse_response(self, result: dict) -> LLMResponse:
        content = ""
        tool_calls = []
        
        for block in result.get("content", []):
            if block.get("type") == "text":
                content += block.get("text", "")
            elif block.get("type") == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.get("id", ""),
                    name=block.get("name", ""),
                    arguments=block.get("input", {})
                ))
        
        finish_reason_map = {
            "end_turn": FinishReason.STOP,
            "tool_use": FinishReason.TOOL_CALLS,
            "max_tokens": FinishReason.LENGTH,
        }
        
        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason=finish_reason_map.get(
                result.get("stop_reason"), 
                FinishReason.STOP
            ),
            usage={
                "input_tokens": result.get("usage", {}).get("input_tokens", 0),
                "output_tokens": result.get("usage", {}).get("output_tokens", 0)
            },
            raw_response=result
        )
    
    def _parse_stream_event(self, data: dict) -> Optional[LLMResponse]:
        event_type = data.get("type", "")
        
        if event_type == "content_block_delta":
            delta = data.get("delta", {})
            if delta.get("type") == "text_delta":
                return LLMResponse(
                    content=delta.get("text", ""),
                    finish_reason=FinishReason.STOP
                )
        
        return None


__all__ = ["AnthropicProvider"]
