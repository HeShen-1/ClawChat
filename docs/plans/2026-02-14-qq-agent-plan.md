# ClawChat MVP 实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 构建 ClawChat MVP，实现 QQ 群聊/私聊 AI 对话能力

**Architecture:** Gateway(Node.js) + Runner(Python) 架构，WebSocket + JSON-RPC 通信

**Tech Stack:** Node.js/TypeScript, Python, OneBot v11, NapCat, LangChain

---

## Phase 1: 基础框架搭建

### Task 1: 创建项目目录结构

**Files:**
- Create: `gateway/package.json`
- Create: `gateway/tsconfig.json`
- Create: `gateway/src/index.ts`
- Create: `gateway/src/channels/qq/index.ts`
- Create: `gateway/src/core/router.ts`
- Create: `gateway/src/core/session.ts`
- Create: `gateway/src/core/rpc.ts`
- Create: `gateway/src/server/ws.ts`
- Create: `gateway/src/server/http.ts`
- Create: `runner/pyproject.toml`
- Create: `runner/src/__init__.py`
- Create: `runner/src/agent/__init__.py`
- Create: `runner/src/memory/__init__.py`
- Create: `runner/src/llm/__init__.py`
- Create: `runner/src/tools/__init__.py`
- Create: `config.yaml`

**Step 1: 创建目录结构**

```bash
mkdir -p gateway/src/{channels/qq,core,server}
mkdir -p runner/src/{agent,memory,llm,tools}
```

**Step 2: 创建 Gateway package.json**

```json
{
  "name": "@clawchat/gateway",
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "tsx watch src/index.ts",
    "build": "tsc",
    "start": "node dist/index.js"
  },
  "dependencies": {
    "ws": "^8.16.0",
    "yaml": "^2.3.4",
    "uuid": "^9.0.1"
  },
  "devDependencies": {
    "@types/ws": "^8.5.10",
    "@types/uuid": "^9.0.7",
    "typescript": "^5.3.3",
    "tsx": "^4.7.0"
  }
}
```

**Step 3: 创建 Gateway tsconfig.json**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "node",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "outDir": "dist",
    "rootDir": "src"
  },
  "include": ["src/**/*"]
}
```

**Step 4: 创建 Gateway 入口**

```typescript
// gateway/src/index.ts
import { startWsServer } from './server/ws.js';
import { startHttpServer } from './server/http.js';
import { loadConfig } from './config.js';

async function main() {
  const config = loadConfig();
  
  await startWsServer(config.gateway.port);
  await startHttpServer(config.gateway.httpPort);
  
  console.log('Gateway started');
}

main().catch(console.error);
```

**Step 5: 创建配置文件**

```yaml
# config.yaml
gateway:
  host: "0.0.0.0"
  port: 18789
  httpPort: 18793

runner:
  host: "127.0.0.1"
  port: 18789

channels:
  qq:
    enabled: true
    wsEndpoint: "ws://127.0.0.1:5700"
    trigger:
      group:
        at: true
        keyword: ["/"]
      private:
        enabled: true

llm:
  provider: "openai"
  model: "gpt-4"
  apiKey: "${OPENAI_API_KEY}"

security:
  bash:
    allowed:
      - git
      - npm
      - node
      - python
      - pip
    forbidden:
      - "rm -rf /"
      - "sudo"
      - "curl.*|sh"
  file:
    allowedPaths:
      - "${workspace}/*"
    maxFileSize: 10485760
  toolsTimeout: 30000

memory:
  workspace: "~/.clawchat/workspace"
```

**Step 6: Commit**

```bash
git add gateway runner config.yaml
git commit -m "feat: create project structure"
```

---

### Task 2: 创建基础 Gateway 服务器

**Files:**
- Modify: `gateway/src/server/ws.ts`
- Modify: `gateway/src/server/http.ts`
- Modify: `gateway/src/config.ts`

**Step 1: 创建 WebSocket 服务器**

```typescript
// gateway/src/server/ws.ts
import { WebSocketServer, WebSocket } from 'ws';
import { handleMessage } from '../core/router.js';

interface Client {
  ws: WebSocket;
  id: string;
}

const clients = new Map<string, Client>();

export async function startWsServer(port: number): Promise<void> {
  const wss = new WebSocketServer({ port, host: '127.0.0.1' });
  
  wss.on('connection', (ws, req) => {
    const clientId = `client_${Date.now()}`;
    clients.set(clientId, { ws, id: clientId });
    
    ws.on('message', async (data) => {
      try {
        const message = JSON.parse(data.toString());
        await handleMessage(message, clientId);
      } catch (error) {
        console.error('Message error:', error);
      }
    });
    
    ws.on('close', () => {
      clients.delete(clientId);
    });
  });
  
  console.log(`WebSocket server running on port ${port}`);
}

export function sendToClient(clientId: string, data: unknown): void {
  const client = clients.get(clientId);
  if (client?.ws.readyState === WebSocket.OPEN) {
    client.ws.send(JSON.stringify(data));
  }
}
```

**Step 2: 创建 HTTP 服务器**

```typescript
// gateway/src/server/http.ts
import http from 'http';

export async function startHttpServer(port: number): Promise<void> {
  const server = http.createServer(async (req, res) => {
    if (req.url === '/health') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ status: 'ok' }));
      return;
    }
    
    res.writeHead(404);
    res.end('Not Found');
  });
  
  server.listen(port, () => {
    console.log(`HTTP server running on port ${port}`);
  });
}
```

**Step 3: 创建配置加载**

```typescript
// gateway/src/config.ts
import fs from 'fs';
import path from 'path';
import YAML from 'yaml';

export interface Config {
  gateway: {
    host: string;
    port: number;
    httpPort: number;
  };
  runner: {
    host: string;
    port: number;
  };
  channels: {
    qq: {
      enabled: boolean;
      wsEndpoint: string;
      trigger: {
        group: { at: boolean; keyword: string[] };
        private: { enabled: boolean };
      };
    };
  };
}

export function loadConfig(): Config {
  const configPath = path.resolve(process.cwd(), 'config.yaml');
  const content = fs.readFileSync(configPath, 'utf-8');
  return YAML.parse(content) as Config;
}
```

**Step 4: 运行测试**

Run: `cd gateway && npm install && npm run dev`
Expected: 服务器启动成功

**Step 5: Commit**

```bash
git add gateway/src/server gateway/src/config.ts
git commit -m "feat: add basic server implementation"
```

---

## Phase 2: QQ 接入

### Task 3: 实现 QQ 适配器

**Files:**
- Create: `gateway/src/channels/qq/client.ts`
- Modify: `gateway/src/channels/qq/index.ts`

**Step 1: 创建 QQ 客户端**

```typescript
// gateway/src/channels/qq/client.ts
import WebSocket from 'ws';

export interface OneBotMessage {
  post_type: string;
  message_type: string;
  sub_type?: string;
  user_id?: number;
  group_id?: number;
  message?: string;
  raw_message?: string;
  message_id?: number;
  self_id?: number;
}

export interface QQConfig {
  wsEndpoint: string;
}

export class QQClient {
  private ws: WebSocket | null = null;
  private config: QQConfig;
  private messageHandler: ((msg: OneBotMessage) => void) | null = null;

  constructor(config: QQConfig) {
    this.config = config;
  }

  async connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.config.wsEndpoint);
      
      this.ws.on('open', () => {
        console.log('QQ client connected');
        resolve();
      });
      
      this.ws.on('message', (data) => {
        try {
          const msg = JSON.parse(data.toString()) as OneBotMessage;
          if (msg.post_type === 'message' && this.messageHandler) {
            this.messageHandler(msg);
          }
        } catch (error) {
          console.error('Parse error:', error);
        }
      });
      
      this.ws.on('error', reject);
    });
  }

  onMessage(handler: (msg: OneBotMessage) => void): void {
    this.messageHandler = handler;
  }

  async sendPrivateMessage(userId: number, message: string): Promise<void> {
    await this.send('send_private_msg', { user_id: userId, message });
  }

  async sendGroupMessage(groupId: number, message: string): Promise<void> {
    await this.send('send_group_msg', { group_id: groupId, message });
  }

  private async send(action: string, params: Record<string, unknown>): Promise<void> {
    if (!this.ws) throw new Error('Not connected');
    
    const payload = { action, params, echo: Date.now().toString() };
    this.ws.send(JSON.stringify(payload));
  }
}
```

**Step 2: 创建统一消息格式**

```typescript
// gateway/src/channels/qq/types.ts
export interface UnifiedMessage {
  id: string;
  platform: 'qq';
  type: 'text' | 'image' | 'file' | 'voice';
  sender: {
    id: string;
    name: string;
    groupId?: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  content: string;
  raw: unknown;
  timestamp: number;
}
```

**Step 3: 实现消息转换**

```typescript
// gateway/src/channels/qq/index.ts
import { QQClient, OneBotMessage } from './client.js';
import { UnifiedMessage } from './types.js';
import { v4 as uuidv4 } from 'uuid';
import { loadConfig } from '../../config.js';

export class QQChannel {
  private client: QQClient;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;

  constructor() {
    const config = loadConfig();
    this.client = new QQClient({
      wsEndpoint: config.channels.qq.wsEndpoint,
    });
  }

  async connect(): Promise<void> {
    await this.client.connect();
    this.client.onMessage((msg) => {
      const unified = this.normalize(msg);
      if (this.shouldRespond(unified) && this.messageHandler) {
        this.messageHandler(unified);
      }
    });
  }

  onMessage(handler: (msg: UnifiedMessage) => void): void {
    this.messageHandler = handler;
  }

  async sendMessage(targetId: string, targetType: 'private' | 'group', content: string): Promise<void> {
    const id = parseInt(targetId);
    if (targetType === 'private') {
      await this.client.sendPrivateMessage(id, content);
    } else {
      await this.client.sendGroupMessage(id, content);
    }
  }

  private normalize(msg: OneBotMessage): UnifiedMessage {
    const isGroup = msg.message_type === 'group';
    const id = isGroup ? msg.group_id!.toString() : msg.user_id!.toString();
    
    return {
      id: uuidv4(),
      platform: 'qq',
      type: 'text',
      sender: {
        id: msg.user_id!.toString(),
        name: `User_${msg.user_id}`,
        groupId: isGroup ? msg.group_id!.toString() : undefined,
      },
      chat: {
        id,
        type: isGroup ? 'group' : 'private',
      },
      content: msg.message || msg.raw_message || '',
      raw: msg,
      timestamp: Date.now(),
    };
  }

  private shouldRespond(msg: UnifiedMessage): boolean {
    const config = loadConfig();
    const trigger = config.channels.qq.trigger;
    
    if (msg.chat.type === 'private') {
      return trigger.private.enabled;
    }
    
    if (msg.chat.type === 'group') {
      const hasAt = msg.content.includes('[CQ:at,');
      const hasKeyword = trigger.group.keyword.some(k => msg.content.startsWith(k));
      return (trigger.group.at && hasAt) || hasKeyword;
    }
    
    return false;
  }
}
```

**Step 4: 运行测试**

Run: `cd gateway && npm run dev`
Expected: 服务器启动，等待 QQ 连接

**Step 5: Commit**

```bash
git add gateway/src/channels
git commit -m "feat: add QQ adapter implementation"
```

---

## Phase 3: Runner 核心

### Task 4: 实现 LLM 客户端

**Files:**
- Create: `runner/src/llm/client.py`
- Create: `runner/src/llm/__init__.py`

**Step 1: 创建 LLM 客户端**

```python
# runner/src/llm/client.py
import os
import json
from typing import Optional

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
        # Anthropic implementation
        pass
    
    def _parse_response(self, result: dict) -> dict:
        if "choices" in result:
            choice = result["choices"][0]
            return {
                "content": choice["message"]["content"],
                "tool_calls": choice["message"].get("tool_calls", [])
            }
        return {"content": "", "tool_calls": []}
```

**Step 2: 创建 LLM 初始化**

```python
# runner/src/llm/__init__.py
from .client import LLMClient

__all__ = ["LLMClient"]
```

**Step 3: Commit**

```bash
git add runner/src/llm
git commit -m "feat: add LLM client"
```

---

### Task 5: 实现工具系统

**Files:**
- Create: `runner/src/tools/file.py`
- Create: `runner/src/tools/bash.py`
- Create: `runner/src/tools/__init__.py`

**Step 1: 创建文件工具**

```python
# runner/src/tools/file.py
import os
from pathlib import Path
from typing import Any

class FileTool:
    def __init__(self, workspace: str):
        self.workspace = Path(workspace).expanduser()
    
    async def read(self, path: str) -> dict[str, Any]:
        full_path = self._resolve_path(path)
        if not full_path.exists():
            return {"success": False, "error": "File not found"}
        
        content = full_path.read_text(encoding="utf-8")
        return {"success": True, "content": content}
    
    async def write(self, path: str, content: str) -> dict[str, Any]:
        full_path = self._resolve_path(path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")
        return {"success": True}
    
    def _resolve_path(self, path: str) -> Path:
        full_path = (self.workspace / path).resolve()
        if not str(full_path).startswith(str(self.workspace)):
            raise ValueError("Path outside workspace")
        return full_path
```

**Step 2: 创建 Bash 工具**

```python
# runner/src/tools/bash.py
import asyncio
import re
from typing import Any

class BashTool:
    def __init__(self, allowed: list[str], forbidden: list[str], timeout: int):
        self.allowed = allowed
        self.forbidden = forbidden
        self.timeout = timeout / 1000  # ms to seconds
    
    async def execute(self, command: str) -> dict[str, Any]:
        # Security checks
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
        # Check forbidden patterns
        for pattern in self.forbidden:
            if re.search(pattern, command):
                return False
        
        # Check allowed commands
        cmd_parts = command.strip().split()
        if not cmd_parts:
            return False
        
        base_cmd = cmd_parts[0]
        if base_cmd not in self.allowed:
            return False
        
        return True
```

**Step 3: 创建工具注册**

```python
# runner/src/tools/__init__.py
from .file import FileTool
from .bash import BashTool

class ToolRegistry:
    def __init__(self, config: dict):
        self.tools = {
            "file": FileTool(config["workspace"]),
            "bash": BashTool(
                config["allowed"],
                config["forbidden"],
                config["timeout"]
            )
        }
    
    async def execute(self, tool_name: str, **kwargs) -> dict:
        tool = self.tools.get(tool_name)
        if not tool:
            return {"success": False, "error": f"Tool {tool_name} not found"}
        
        method = getattr(tool, kwargs.get("method", "execute"), None)
        if not method:
            return {"success": False, "error": f"Method not found"}
        
        return await method(**kwargs)

__all__ = ["ToolRegistry", "FileTool", "BashTool"]
```

**Step 4: Commit**

```bash
git add runner/src/tools
git commit -m "feat: add tool system"
```

---

### Task 6: 实现 Agent 循环

**Files:**
- Create: `runner/src/agent/runner.py`
- Create: `runner/src/agent/prompt.py`
- Create: `runner/src/agent/__init__.py`

**Step 1: 创建 Prompt 模板**

```python
# runner/src/agent/prompt.py
SYSTEM_PROMPT = """你是一个智能助手，可以帮助用户完成任务。

可用工具：
- file: 读取和写入文件
- bash: 执行命令行

注意：
- 安全第一，不要执行危险命令
- 文件操作仅限于工作目录
"""

def build_prompt(message: str, context: list[str]) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    # Add context
    for ctx in context:
        messages.append({"role": "system", "content": f"上下文:\n{ctx}"})
    
    # Add user message
    messages.append({"role": "user", "content": message})
    
    return messages
```

**Step 2: 创建 Agent 运行器**

```python
# runner/src/agent/runner.py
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
                # Execute tools
                for tool_call in response["tool_calls"]:
                    result = await self._execute_tool(tool_call)
                    messages.append({
                        "role": "assistant",
                        "content": f"Tool result: {result}"
                    })
            else:
                # Direct response
                return response.get("content", "")
        
        return "已达到最大调用次数"
    
    async def _execute_tool(self, tool_call: dict) -> str:
        # Parse tool call
        tool_name = tool_call.get("function", {}).get("name")
        args = tool_call.get("function", {}).get("arguments", "{}")
        
        result = await self.tools.execute(tool_name, **eval(args))
        return str(result)
```

**Step 3: Commit**

```bash
git add runner/src/agent
git commit -m "feat: add agent runner"
```

---

## Phase 4: 记忆系统

### Task 7: 实现基础记忆

**Files:**
- Create: `runner/src/memory/store.py`
- Create: `runner/src/memory/__init__.py`

**Step 1: 创建记忆存储**

```python
# runner/src/memory/store.py
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any

class MemoryStore:
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir).expanduser()
        self.memories_dir = self.data_dir / "memories"
        self.conversations_dir = self.data_dir / "conversations"
        
        self.memories_dir.mkdir(parents=True, exist_ok=True)
        self.conversations_dir.mkdir(parents=True, exist_ok=True)
    
    async def load_context(self, chat_id: str) -> list[str]:
        context = []
        
        # Load today's memory
        today = datetime.now().strftime("%Y-%m-%d")
        today_file = self.memories_dir / f"{today}.md"
        if today_file.exists():
            context.append(today_file.read_text(encoding="utf-8"))
        
        # Load yesterday's memory
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        yesterday_file = self.memories_dir / f"{yesterday}.md"
        if yesterday_file.exists():
            context.append(yesterday_file.read_text(encoding="utf-8"))
        
        # Load conversation history
        conv_file = self.conversations_dir / f"{chat_id}.jsonl"
        if conv_file.exists():
            history = self._load_history(conv_file)
            context.append(history)
        
        return context
    
    def _load_history(self, file: Path, limit: int = 10) -> str:
        lines = file.read_text(encoding="utf-8").splitlines()
        recent = lines[-limit:] if len(lines) > limit else lines
        
        history = []
        for line in recent:
            data = eval(line)  # Simple JSONL parse
            history.append(f"User: {data.get('user', '')}")
            history.append(f"Assistant: {data.get('assistant', '')}")
        
        return "\n".join(history)
    
    async def save_message(self, chat_id: str, role: str, content: str):
        conv_file = self.conversations_dir / f"{chat_id}.jsonl"
        with open(conv_file, "a", encoding="utf-8") as f:
            f.write(f'{{"role": "{role}", "content": "{content}", "timestamp": {datetime.now().timestamp()}}}\n')
```

**Step 2: Commit**

```bash
git add runner/src/memory
git commit -m "feat: add memory system"
```

---

## Phase 5: 集成

### Task 8: Gateway 与 Runner 集成

**Files:**
- Modify: `gateway/src/core/rpc.ts`
- Modify: `gateway/src/core/router.ts`
- Create: `runner/src/server/ws.py`

**Step 1: 创建 Runner WebSocket 服务器**

```python
# runner/src/server/ws.py
import asyncio
import json
from typing import Any

class RunnerServer:
    def __init__(self, host: str, port: int, runner):
        self.host = host
        self.port = port
        self.runner = runner
        self.clients = set()
    
    async def start(self):
        server = await asyncio.start_server(
            self._handle_client,
            self.host,
            self.port
        )
        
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
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self.clients.discard(writer)
            writer.close()
    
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
```

**Step 2: 修改 Gateway RPC 客户端**

```typescript
// gateway/src/core/rpc.ts
import WebSocket from 'ws';

export class RpcClient {
  private ws: WebSocket | null = null;
  private host: string;
  private port: number;

  constructor(host: string, port: number) {
    this.host = host;
    this.port = port;
  }

  async connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(`ws://${this.host}:${this.port}`);
      
      this.ws.on('open', resolve);
      this.ws.on('error', reject);
    });
  }

  async sendMessage(content: string, context: string[]): Promise<string> {
    if (!this.ws) throw new Error('Not connected');

    return new Promise((resolve, reject) => {
      const request = {
        jsonrpc: '2.0',
        method: 'sendMessage',
        params: { content, context },
        id: Date.now().toString()
      };

      this.ws!.send(JSON.stringify(request));
      
      let response = '';
      const handler = (data: Buffer) => {
        response += data.toString();
        try {
          const result = JSON.parse(response);
          resolve(result.result.content);
        } catch {
          // Continue accumulating
        }
      };
      
      this.ws!.once('message', handler);
      
      setTimeout(() => reject(new Error('Timeout')), 120000);
    });
  }
}
```

**Step 3: 修改 Router**

```typescript
// gateway/src/core/router.ts
import { RpcClient } from './rpc.js';
import { QQChannel } from '../channels/qq/index.js';
import { loadConfig } from '../config.js';
import { sendToClient } from '../server/ws.js';

const config = loadConfig();
const rpcClient = new RpcClient(config.runner.host, config.runner.port);
const qqChannel = new QQChannel();

export async function handleMessage(message: any, clientId: string): Promise<void> {
  try {
    const response = await rpcClient.sendMessage(message.content, []);
    
    await qqChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response
    );
  } catch (error) {
    console.error('Handle message error:', error);
  }
}

export async function initRouter(): Promise<void> {
  await rpcClient.connect();
  
  qqChannel.onMessage(async (msg) => {
    await handleMessage(msg, '');
  });
  
  await qqChannel.connect();
}
```

**Step 4: Commit**

```bash
git add gateway/src/core runner/src/server
git commit -m "feat: integrate gateway and runner"
```

---

## 执行选项

**Plan complete and saved to `docs/plans/2026-02-14-qq-agent-plan.md`. Two execution options:**

**1. Subagent-Driven (this session)** - I dispatch fresh subagent per task, review between tasks, fast iteration

**2. Parallel Session (separate)** - Open new session with executing-plans, batch execution with checkpoints

**Which approach?**
