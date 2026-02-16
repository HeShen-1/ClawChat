import asyncio
import re
from typing import Any
from .base import BaseTool
from .schema import ToolSchema, ToolResult, ToolParameter, ToolCategory


class BashTool(BaseTool):
    def __init__(self, allowed: list[str], forbidden: list[str], timeout: int):
        self.allowed = allowed
        self.forbidden = forbidden
        self.timeout = timeout / 1000
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="bash",
            description="执行 Bash 命令",
            parameters=[
                ToolParameter(
                    name="command",
                    type="string",
                    description="要执行的命令"
                )
            ],
            category=ToolCategory.SYSTEM,
            dangerous=True,
            requires_confirmation=True
        )
    
    async def execute(self, command: str) -> ToolResult:
        if not self._is_allowed(command):
            return ToolResult(
                success=False,
                output="",
                error="Command not allowed"
            )
        
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.timeout
            )
            
            output = stdout.decode("utf-8", errors="replace")
            error_output = stderr.decode("utf-8", errors="replace")
            
            if process.returncode != 0:
                return ToolResult(
                    success=False,
                    output=output,
                    error=error_output or f"Exit code: {process.returncode}",
                    data={"returncode": process.returncode}
                )
            
            return ToolResult(
                success=True,
                output=output,
                data={
                    "returncode": process.returncode,
                    "stderr": error_output
                }
            )
        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                output="",
                error=f"Command timeout ({self.timeout}s)"
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=str(e)
            )
    
    def _is_allowed(self, command: str) -> bool:
        for pattern in self.forbidden:
            if re.search(pattern, command):
                return False
        
        cmd_parts = command.strip().split()
        if not cmd_parts:
            return False
        
        base_cmd = cmd_parts[0]
        if base_cmd not in self.allowed:
            return False
        
        return True


__all__ = ["BashTool"]
