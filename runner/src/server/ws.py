import asyncio
import json
from typing import Any
import websockets
from websockets.server import serve
from ..utils import log_info, log_error, log_warn


class RunnerServer:
    def __init__(self, host: str, port: int, runner):
        self.host = host
        self.port = port
        self.runner = runner
        self.clients = set()
        self._server = None
    
    async def start(self):
        log_info("Runner", "Server starting", {"host": self.host, "port": self.port})
        async with serve(self._handle_client, self.host, self.port):
            await asyncio.Future()
    
    async def _handle_client(self, websocket):
        addr = websocket.remote_address
        log_info("Runner", "Client connected", {"address": str(addr)})
        
        self.clients.add(websocket)
        
        try:
            async for data in websocket:
                try:
                    message = json.loads(data)
                    await self._handle_message(message, websocket)
                except json.JSONDecodeError as e:
                    log_error("Runner", "JSON decode error", {"error": str(e)})
                    await websocket.send(json.dumps({
                        "jsonrpc": "2.0",
                        "error": {"code": -32700, "message": "Parse error"},
                        "id": None
                    }))
        except websockets.exceptions.ConnectionClosed:
            log_info("Runner", "Client disconnected", {"address": str(addr)})
        except Exception as e:
            log_error("Runner", "Connection error", {"error": str(e)})
        finally:
            self.clients.discard(websocket)
    
    async def _handle_message(self, message: dict, websocket):
        method = message.get("method")
        params = message.get("params", {})
        msg_id = message.get("id")
        
        log_info("Runner", "Request received", {"method": method, "id": msg_id})
        
        if method == "sendMessage":
            content = params.get("content", "")[:100]
            chat_type = params.get("chat_type", "private")
            platform = params.get("platform", "qq")
            log_info("Runner", "Processing message", {
                "content_preview": content + "..." if len(params.get("content", "")) > 100 else content,
                "chat_type": chat_type,
                "platform": platform
            })
            
            result = await self.runner.run(
                params.get("content", ""),
                params.get("context", []),
                chat_id=params.get("chat_id", "default"),
                chat_type=chat_type,
                platform=platform
            )
            
            response = {
                "jsonrpc": "2.0",
                "result": {"content": result},
                "id": msg_id
            }
            
            log_info("Runner", "Response sent", {"id": msg_id, "result_length": len(result)})
            await websocket.send(json.dumps(response))
