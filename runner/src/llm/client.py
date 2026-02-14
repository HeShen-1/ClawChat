import os
import json
from typing import Optional, Any

class LLMClient:
    def __init__(self, provider: str, model: str, api_key: str):
        self.provider = provider
        self.model = model
        self.api_key = api_key
    
    async def chat(self, messages: list[dict]) -> dict:
        if self.provider == "openai":
            return await self._openai_chat(messages)
        elif self.provider == "anthropic":
            return await self._anthropic_chat(messages)
        else:
            raise ValueError(f"Unknown provider: {self.provider}")
    
    async def _openai_chat(self, messages: list[dict]) -> dict:
        import aiohttp
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload
            ) as resp:
                result = await resp.json()
                return self._parse_response(result)
    
    async def _anthropic_chat(self, messages: list[dict]) -> dict:
        import aiohttp
        
        system_msg = ""
        user_msg = ""
        for msg in messages:
            if msg.get("role") == "system":
                system_msg = msg.get("content", "")
            elif msg.get("role") == "user":
                user_msg = msg.get("content", "")
        
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
        
        payload = {
            "model": self.model,
            "max_tokens": 4096,
            "system": system_msg,
            "messages": [{"role": "user", "content": user_msg}]
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=payload
            ) as resp:
                result = await resp.json()
                return {
                    "content": result.get("content", [{}])[0].get("text", ""),
                    "tool_calls": []
                }
    
    def _parse_response(self, result: dict) -> dict:
        if "choices" in result:
            choice = result["choices"][0]
            return {
                "content": choice["message"]["content"],
                "tool_calls": choice["message"].get("tool_calls", [])
            }
        return {"content": "", "tool_calls": []}
