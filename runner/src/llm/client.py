import os
import json
from typing import Optional, Any

PROVIDER_ENDPOINTS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "modelscope": "https://api-inference.modelscope.cn/v1",
    "qwen": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
    "zhipu": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
    "kimi": "https://api.moonshot.cn/v1/chat/completions",
    "deepseek": "https://api.deepseek.com",
    "volcengine": "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "google": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
}


class LLMClient:
    def __init__(self, provider: str, model: str, api_key: str, extra_config: dict | None = None):
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.extra_config = extra_config or {}
    
    async def chat(self, messages: list[dict]) -> dict:
        if self.provider == "openai":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "anthropic":
            return await self._anthropic_chat(messages)
        elif self.provider == "modelscope":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "qwen":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "zhipu":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "kimi":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "deepseek":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "volcengine":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "openrouter":
            return await self._openai_compatible_chat(messages)
        elif self.provider == "google":
            return await self._google_chat(messages)
        else:
            raise ValueError(f"Unknown provider: {self.provider}")
    
    async def _openai_compatible_chat(self, messages: list[dict]) -> dict:
        import aiohttp
        
        endpoint = self.extra_config.get("endpoint", PROVIDER_ENDPOINTS.get(self.provider))
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/ClawChat"
            headers["X-Title"] = "ClawChat"
        
        if self.provider == "volcengine":
            headers["X-Region"] = "cn-beijing"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                endpoint,
                headers=headers,
                json=payload
            ) as resp:
                result = await resp.json()
                
                if resp.status != 200:
                    error_msg = result.get("error", {}).get("message", str(result))
                    raise Exception(f"API Error ({self.provider}): {error_msg}")
                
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
    
    async def _google_chat(self, messages: list[dict]) -> dict:
        import aiohttp
        
        contents = []
        for msg in messages:
            role = "model" if msg.get("role") == "assistant" else "user"
            contents.append({
                "role": role,
                "parts": [{"text": msg.get("content", "")}]
            })
        
        prompt = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                prompt = msg.get("content", "")
                break
        
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        
        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 4096
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                endpoint,
                json=payload
            ) as resp:
                result = await resp.json()
                
                if resp.status != 200:
                    error_msg = result.get("error", {}).get("message", str(result))
                    raise Exception(f"Google API Error: {error_msg}")
                
                content = ""
                if result.get("candidates"):
                    candidate = result["candidates"][0]
                    if candidate.get("content") and candidate["content"].get("parts"):
                        content = candidate["content"]["parts"][0].get("text", "")
                
                return {"content": content, "tool_calls": []}

    def _parse_response(self, result: dict) -> dict:
        if "choices" in result:
            choice = result["choices"][0]
            return {
                "content": choice["message"].get("content", ""),
                "tool_calls": choice["message"].get("tool_calls", [])
            }
        if "content" in result:
            return {
                "content": result["content"][0].get("text", "") if isinstance(result["content"], list) else result["content"],
                "tool_calls": []
            }
        return {"content": "", "tool_calls": []}
