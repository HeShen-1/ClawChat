import asyncio
from typing import Optional

from .types import Skill, SkillExecutionContext, SkillResult
from tools.executor import ToolExecutor


class SkillExecutor:
    def __init__(
        self,
        llm_gateway,
        tool_executor: Optional[ToolExecutor] = None,
        default_timeout: int = 60
    ):
        self.llm_gateway = llm_gateway
        self.tool_executor = tool_executor
        self.default_timeout = default_timeout
    
    async def execute(
        self,
        skill: Skill,
        context: SkillExecutionContext
    ) -> SkillResult:
        try:
            return await asyncio.wait_for(
                self._execute_internal(skill, context),
                timeout=skill.metadata.max_execution_time or self.default_timeout
            )
        except asyncio.TimeoutError:
            return SkillResult(
                success=False,
                response="",
                error=f"Skill execution timeout ({skill.metadata.max_execution_time}s)"
            )
        except Exception as e:
            return SkillResult(
                success=False,
                response="",
                error=str(e)
            )
    
    async def _execute_internal(
        self,
        skill: Skill,
        context: SkillExecutionContext
    ) -> SkillResult:
        messages = self._build_messages(skill, context)
        
        if skill.tools and self.tool_executor:
            for tool_name in skill.tools:
                tool = self.tool_executor._registry.get(tool_name)
                if tool:
                    self.llm_gateway.register_tool(
                        tool.schema.to_tool_definition()
                    )
        
        async def tool_handler(name: str, args: dict) -> str:
            if not self.tool_executor:
                return "Tool executor not available"
            result = await self.tool_executor.execute(name, args)
            return result.to_string()
        
        response = await self.llm_gateway.chat_with_tool_execution(
            messages=messages,
            tool_executor=tool_handler,
            max_iterations=5
        )
        
        return SkillResult(
            success=True,
            response=response.content,
            used_tools=[]
        )
    
    def _build_messages(
        self,
        skill: Skill,
        context: SkillExecutionContext
    ) -> list[dict]:
        system_prompt = f"""你正在执行 Skill: {skill.name}

{skill.instructions}

请根据用户的请求执行相应的操作。"""

        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        if context.conversation_history:
            for hist in context.conversation_history[-10:]:
                messages.append(hist)
        
        messages.append({
            "role": "user",
            "content": context.user_message
        })
        
        return messages


__all__ = ["SkillExecutor"]
