import asyncio
import json
from typing import Any


class RunnerServer:
    def __init__(self, host: str, port: int, runner):
        self.host = host
        self.port = port
        self.runner = runner
        self.clients = set()
        self._server = None
    
    async def start(self):
        server = await asyncio.start_server(
            self._handle_client,
            self.host,
            self.port
        )
        self._server = server
        
        async with server:
            await server.serve_forever()
    
    async def _handle_client(self, reader, writer):
        addr = writer.get_extra_info('peername')
        print(f"Client connected: {addr}")
        
        self.clients.add(writer)
        
        try:
            while True:
                data = await reader.read(1024)
                if not data:
                    break
                
                message = json.loads(data.decode())
                await self._handle_message(message, writer)
        except asyncio.CancelledError:
            print(f"Client disconnected: {addr}")
            raise
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self.clients.discard(writer)
            writer.close()
            await writer.wait_closed()
    
    async def _handle_message(self, message: dict, writer):
        method = message.get("method")
        params = message.get("params", {})
        
        if method == "sendMessage":
            result = await self.runner.run(
                params.get("content", ""),
                params.get("context", [])
            )
            
            response = {
                "jsonrpc": "2.0",
                "result": {"content": result},
                "id": message.get("id")
            }
            
            writer.write((json.dumps(response) + "\n").encode())
            await writer.drain()
