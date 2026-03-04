import json
import aiohttp
from typing import AsyncIterator, Optional
from ..types import ToolDefinition, LLMResponse, ToolCall, FinishReason
from .base import BaseProvider


class DeepSeekProvider(BaseProvider):
    PROVIDER_NAME = "deepseek"
    SUPPORTS_TOOLS = True
    SUPPORTS_STREAMING = True
    
    DEFAULT_ENDPOINT = "https://api.deepseek.com/v1/chat/completions"
    
    def __init__(self, model: str, api_key: str, **kwargs):
        super().__init__(model, api_key, **kwargs)
        self.endpoint = kwargs.get("endpoint", self.DEFAULT_ENDPOINT)
    
    async def chat(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]] = None,
        **kwargs
    ) -> LLMResponse:
        payload = self._build_payload(messages, tools, kwargs)
        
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
        payload = self._build_payload(messages, tools, kwargs)
        payload["stream"] = True
        
        tool_calls_accumulator = {}
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.endpoint,
                headers=self._get_headers(),
                json=payload
            ) as resp:
                async for line in resp.content:
                    line = line.decode("utf-8").strip()
                    if not line or line == "data: [DONE]":
                        continue
                    
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            chunk = self._parse_stream_chunk(data, tool_calls_accumulator)
                            if chunk:
                                yield chunk
                        except json.JSONDecodeError:
                            continue
    
    def _get_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def _build_payload(
        self, 
        messages: list[dict], 
        tools: Optional[list[ToolDefinition]],
        kwargs: dict
    ) -> dict:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self.config.get("temperature", 0.7)),
            "max_tokens": kwargs.get("max_tokens", self.config.get("max_tokens", 4096))
        }
        
        if tools:
            payload["tools"] = [t.to_openai_format() for t in tools]
        
        return payload
    
    def _parse_response(self, result: dict) -> LLMResponse:
        choice = result.get("choices", [{}])[0]
        message = choice.get("message", {})
        
        tool_calls = []
        for tc in message.get("tool_calls", []):
            tool_calls.append(ToolCall.from_openai(tc))
        
        finish_reason_map = {
            "stop": FinishReason.STOP,
            "tool_calls": FinishReason.TOOL_CALLS,
            "length": FinishReason.LENGTH,
        }
        
        return LLMResponse(
            content=message.get("content") or "",
            tool_calls=tool_calls,
            finish_reason=finish_reason_map.get(
                choice.get("finish_reason"), 
                FinishReason.STOP
            ),
            usage=result.get("usage"),
            raw_response=result
        )
    
    def _parse_stream_chunk(self, data: dict, tool_calls_accumulator: dict) -> Optional[LLMResponse]:
        choices = data.get("choices", [])
        if not choices:
            return None
        
        delta = choices[0].get("delta", {})
        finish_reason = choices[0].get("finish_reason")
        
        content = delta.get("content", "")
        
        if "tool_calls" in delta:
            for tc in delta["tool_calls"]:
                idx = tc.get("index", 0)
                if idx not in tool_calls_accumulator:
                    tool_calls_accumulator[idx] = {
                        "id": tc.get("id", ""),
                        "name": "",
                        "arguments": ""
                    }
                
                if tc.get("id"):
                    tool_calls_accumulator[idx]["id"] = tc["id"]
                
                if "function" in tc:
                    func = tc["function"]
                    if func.get("name"):
                        tool_calls_accumulator[idx]["name"] = func["name"]
                    if func.get("arguments"):
                        tool_calls_accumulator[idx]["arguments"] += func["arguments"]
        
        finish_reason_enum = FinishReason.STOP
        if finish_reason == "tool_calls":
            finish_reason_enum = FinishReason.TOOL_CALLS
        elif finish_reason == "length":
            finish_reason_enum = FinishReason.LENGTH
        
        if finish_reason == "tool_calls":
            tool_calls = []
            for idx in sorted(tool_calls_accumulator.keys()):
                tc_data = tool_calls_accumulator[idx]
                try:
                    args = json.loads(tc_data["arguments"]) if tc_data["arguments"] else {}
                except json.JSONDecodeError:
                    args = {}
                tool_calls.append(ToolCall(
                    id=tc_data["id"],
                    name=tc_data["name"],
                    arguments=args
                ))
            return LLMResponse(
                content=content,
                tool_calls=tool_calls,
                finish_reason=finish_reason_enum
            )
        
        if not content:
            return None
        
        return LLMResponse(
            content=content,
            finish_reason=finish_reason_enum
        )


__all__ = ["DeepSeekProvider"]
