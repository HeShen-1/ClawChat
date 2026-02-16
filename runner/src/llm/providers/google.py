import json
import aiohttp
from typing import AsyncIterator, Optional
from ..types import ToolDefinition, LLMResponse, FinishReason
from .base import BaseProvider


class GoogleProvider(BaseProvider):
    PROVIDER_NAME = "google"
    SUPPORTS_TOOLS = True
    SUPPORTS_STREAMING = True
    
    DEFAULT_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"
    
    def __init__(self, model: str, api_key: str, **kwargs):
        super().__init__(model, api_key, **kwargs)
        self.endpoint = kwargs.get("endpoint", self.DEFAULT_ENDPOINT)
    
    async def chat(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]] = None,
        **kwargs
    ) -> LLMResponse:
        contents = self._convert_messages(messages)
        
        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": kwargs.get("temperature", self.config.get("temperature", 0.7)),
                "maxOutputTokens": kwargs.get("max_tokens", self.config.get("max_tokens", 4096))
            }
        }
        
        if tools:
            payload["tools"] = [self._format_tool(t) for t in tools]
        
        url = f"{self.endpoint}/{self.model}:generateContent?key={self.api_key}"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers={"Content-Type": "application/json"},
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
        contents = self._convert_messages(messages)
        
        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": kwargs.get("temperature", self.config.get("temperature", 0.7)),
                "maxOutputTokens": kwargs.get("max_tokens", self.config.get("max_tokens", 4096))
            }
        }
        
        if tools:
            payload["tools"] = [self._format_tool(t) for t in tools]
        
        url = f"{self.endpoint}/{self.model}:streamGenerateContent?key={self.api_key}"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers={"Content-Type": "application/json"},
                json=payload
            ) as resp:
                async for line in resp.content:
                    line = line.decode("utf-8").strip()
                    if not line:
                        continue
                    
                    try:
                        if line.startswith("["):
                            line = line[1:]
                        if line.endswith("]"):
                            line = line[:-1]
                        if line.endswith(","):
                            line = line[:-1]
                        
                        data = json.loads(line)
                        chunk = self._parse_stream_chunk(data)
                        if chunk:
                            yield chunk
                    except json.JSONDecodeError:
                        continue
    
    def _convert_messages(self, messages: list[dict]) -> list[dict]:
        contents = []
        for msg in messages:
            role = "model" if msg.get("role") == "assistant" else "user"
            if msg.get("role") != "system":
                contents.append({
                    "role": role,
                    "parts": [{"text": msg.get("content", "")}]
                })
        return contents
    
    def _format_tool(self, tool: ToolDefinition) -> dict:
        return {
            "functionDeclarations": [{
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters
            }]
        }
    
    def _parse_response(self, result: dict) -> LLMResponse:
        content = ""
        if result.get("candidates"):
            candidate = result["candidates"][0]
            if candidate.get("content") and candidate["content"].get("parts"):
                for part in candidate["content"]["parts"]:
                    if part.get("text"):
                        content += part["text"]
        
        return LLMResponse(
            content=content,
            finish_reason=FinishReason.STOP,
            usage={
                "input_tokens": result.get("usageMetadata", {}).get("promptTokenCount", 0),
                "output_tokens": result.get("usageMetadata", {}).get("candidatesTokenCount", 0)
            },
            raw_response=result
        )
    
    def _parse_stream_chunk(self, data: dict) -> Optional[LLMResponse]:
        if not data.get("candidates"):
            return None
        
        candidate = data["candidates"][0]
        if not candidate.get("content") or not candidate["content"].get("parts"):
            return None
        
        content = ""
        for part in candidate["content"]["parts"]:
            if part.get("text"):
                content += part["text"]
        
        if not content:
            return None
        
        return LLMResponse(
            content=content,
            finish_reason=FinishReason.STOP
        )


__all__ = ["GoogleProvider"]
