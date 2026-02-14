from typing import Any
from ..llm import LLMClient
from ..tools import ToolRegistry
from .prompt import build_prompt

class AgentRunner:
    def __init__(
        self,
        llm: LLMClient,
        tools: ToolRegistry,
        max_steps: int = 10
    ):
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps
    
    async def run(self, message: str, context: list[str]) -> str:
        messages = build_prompt(message, context)
        
        for step in range(self.max_steps):
            response = await self.llm.chat(messages)
            
            if response.get("tool_calls"):
                for tool_call in response["tool_calls"]:
                    result = await self._execute_tool(tool_call)
                    messages.append({
                        "role": "assistant",
                        "content": f"Tool result: {result}"
                    })
            else:
                return response.get("content", "")
        
        return "已达到最大调用次数"
    
    async def _execute_tool(self, tool_call: dict) -> str:
        tool_name = tool_call.get("function", {}).get("name")
        args = tool_call.get("function", {}).get("arguments", "{}")
        
        result = await self.tools.execute(tool_name, **eval(args))
        return str(result)
