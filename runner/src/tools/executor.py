import time
import asyncio
from typing import Optional, Callable, Any
from .registry import ToolRegistry
from .schema import ToolResult


class ToolExecutor:
    def __init__(
        self, 
        registry: ToolRegistry,
        default_timeout: float = 30.0,
        max_concurrent: int = 5
    ):
        self._registry = registry
        self._default_timeout = default_timeout
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        
        self._pre_hooks: list[Callable] = []
        self._post_hooks: list[Callable] = []
    
    def add_pre_hook(self, hook: Callable[[str, dict], None]):
        self._pre_hooks.append(hook)
    
    def add_post_hook(self, hook: Callable[[str, dict, ToolResult], None]):
        self._post_hooks.append(hook)
    
    async def execute(
        self, 
        tool_name: str, 
        arguments: dict,
        timeout: Optional[float] = None,
        user_id: Optional[str] = None
    ) -> ToolResult:
        tool = self._registry.get(tool_name)
        if not tool:
            return ToolResult(
                success=False,
                output="",
                error=f"Tool not found: {tool_name}"
            )
        
        valid, error = tool.validate_arguments(arguments)
        if not valid:
            return ToolResult(
                success=False,
                output="",
                error=error
            )
        
        for hook in self._pre_hooks:
            try:
                hook(tool_name, arguments)
            except Exception:
                pass
        
        start_time = time.time()
        
        try:
            async with self._semaphore:
                result = await asyncio.wait_for(
                    tool.execute(**arguments),
                    timeout=timeout or self._default_timeout
                )
        except asyncio.TimeoutError:
            result = ToolResult(
                success=False,
                output="",
                error=f"Tool execution timeout ({timeout or self._default_timeout}s)"
            )
        except Exception as e:
            result = ToolResult(
                success=False,
                output="",
                error=f"Tool execution error: {str(e)}"
            )
        
        execution_time = (time.time() - start_time) * 1000
        result.execution_time_ms = execution_time
        
        for hook in self._post_hooks:
            try:
                hook(tool_name, arguments, result)
            except Exception:
                pass
        
        return result
    
    async def execute_batch(
        self, 
        calls: list[dict],
        timeout: Optional[float] = None,
        user_id: Optional[str] = None
    ) -> list[ToolResult]:
        tasks = [
            self.execute(
                call["name"], 
                call.get("arguments", {}),
                timeout=timeout,
                user_id=user_id
            )
            for call in calls
        ]
        
        return await asyncio.gather(*tasks)
    
    async def execute_tool_calls(
        self, 
        tool_calls: list,
        timeout: Optional[float] = None,
        user_id: Optional[str] = None
    ) -> dict[str, ToolResult]:
        results = {}
        
        for tc in tool_calls:
            result = await self.execute(
                tc.name,
                tc.arguments,
                timeout=timeout,
                user_id=user_id
            )
            results[tc.id] = result
        
        return results


__all__ = ["ToolExecutor"]
