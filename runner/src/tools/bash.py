import asyncio
import re
from typing import Any

class BashTool:
    def __init__(self, allowed: list[str], forbidden: list[str], timeout: int):
        self.allowed = allowed
        self.forbidden = forbidden
        self.timeout = timeout / 1000
    
    async def execute(self, command: str) -> dict[str, Any]:
        if not self._is_allowed(command):
            return {"success": False, "error": "Command not allowed"}
        
        try:
            result = await asyncio.wait_for(
                asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                ),
                timeout=self.timeout
            )
            
            stdout, stderr = await result.communicate()
            return {
                "success": True,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
                "returncode": result.returncode
            }
        except asyncio.TimeoutError:
            return {"success": False, "error": "Command timeout"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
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
