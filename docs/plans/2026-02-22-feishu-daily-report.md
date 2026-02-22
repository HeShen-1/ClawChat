# 飞书机器人与AI日报功能实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在现有ClawChat系统中集成飞书机器人渠道，并实现基于Tavily的AI每日日报功能。

**Architecture:** 复用现有Gateway/Runner架构，在Gateway中实现飞书Channel，在Runner中集成Tavily MCP工具和定时任务调度。日报功能通过定时任务触发，调用Tavily获取AI资讯，生成日报后推送到指定飞书用户。

**Tech Stack:** TypeScript (Gateway), Python (Runner), Feishu SDK, Tavily MCP, node-cron/APScheduler

---

## 模块一：飞书Channel实现

### Task 1: 创建飞书Channel目录结构

**Files:**

- Create: `gateway/src/channels/feishu/client.ts`
- Create: `gateway/src/channels/feishu/index.ts`
- Create: `gateway/src/channels/feishu/types.ts`

**Step 1: 创建types.ts类型定义**

```typescript
// gateway/src/channels/feishu/types.ts

export interface FeishuConfig {
  enabled: boolean;
  appId: string;
  appSecret: string;
  encryptKey?: string;
  verificationToken?: string;
  domain?: "feishu" | "lark";
}

export interface FeishuEvent {
  uuid: string;
  token: string;
  created: number;
  type: string;
  tenant_key: string;
  event: FeishuMessageEvent;
}

export interface FeishuMessageEvent {
  type: string;
  message_id: string;
  chat_id: string;
  chat_type: "p2p" | "group";
  sender: {
    sender_id: {
      open_id: string;
      union_id?: string;
      user_id?: string;
    };
    sender_type: string;
    tenant_key: string;
  };
  create_time: string;
  update_time?: string;
  msg_type: string;
  content: string;
  mentions?: FeishuMention[];
}

export interface FeishuMention {
  key: string;
  id: {
    open_id: string;
    union_id?: string;
    user_id?: string;
  };
  name: string;
  tenant_key: string;
}

export interface FeishuTokenResponse {
  code: number;
  msg: string;
  tenant_access_token: string;
  expire: number;
}

export interface FeishuMessageResponse {
  code: number;
  msg: string;
  data?: {
    message_id: string;
    create_time: string;
  };
}

export interface UnifiedMessage {
  id: string;
  platform: string;
  type: string;
  sender: {
    id: string;
    name: string;
  };
  chat: {
    id: string;
    type: "private" | "group";
  };
  content: string;
  raw: any;
  timestamp: number;
}
```

**Step 2: 验证文件创建**

Run: `ls gateway/src/channels/feishu/`
Expected: 显示 types.ts 文件

---

### Task 2: 实现飞书API客户端

**Files:**

- Create: `gateway/src/channels/feishu/client.ts`

**Step 1: 实现飞书客户端核心类**

```typescript
// gateway/src/channels/feishu/client.ts
import WebSocket from "ws";
import axios from "axios";
import { EventEmitter } from "events";
import {
  FeishuConfig,
  FeishuEvent,
  FeishuTokenResponse,
  FeishuMessageResponse,
  FeishuMessageEvent,
} from "./types.js";
import { logInfo, logError } from "../../utils/logger.js";

const FEISHU_API = "https://open.feishu.cn/open-apis";
const LARK_API = "https://open.larksuite.com/open-apis";

export class FeishuClient extends EventEmitter {
  private config: FeishuConfig;
  private tenantAccessToken: string = "";
  private tokenExpiry: number = 0;
  private ws?: WebSocket;
  private heartbeatInterval?: NodeJS.Timeout;
  private baseUrl: string;

  constructor(config: FeishuConfig) {
    super();
    this.config = config;
    this.baseUrl = config.domain === "lark" ? LARK_API : FEISHU_API;
  }

  async connect(): Promise<void> {
    await this.refreshTenantAccessToken();
    await this.startWebSocket();
    logInfo("FeishuClient", "Connected to Feishu");
  }

  async disconnect(): Promise<void> {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
    }
    if (this.ws) {
      this.ws.close();
    }
    logInfo("FeishuClient", "Disconnected");
  }

  private async refreshTenantAccessToken(): Promise<void> {
    try {
      const response = await axios.post<FeishuTokenResponse>(
        `${this.baseUrl}/auth/v3/tenant_access_token/internal`,
        {
          app_id: this.config.appId,
          app_secret: this.config.appSecret,
        },
      );

      if (response.data.code !== 0) {
        throw new Error(`Failed to get token: ${response.data.msg}`);
      }

      this.tenantAccessToken = response.data.tenant_access_token;
      this.tokenExpiry = Date.now() + (response.data.expire - 300) * 1000;

      logInfo("FeishuClient", "Token refreshed", {
        expires_in: response.data.expire,
      });

      // 自动刷新token
      setTimeout(
        () => this.refreshTenantAccessToken(),
        response.data.expire * 1000 - 300000,
      );
    } catch (error) {
      logError("FeishuClient", "Failed to refresh token", {
        error: String(error),
      });
      throw error;
    }
  }

  private async startWebSocket(): Promise<void> {
    return new Promise((resolve, reject) => {
      const wsUrl = `${this.baseUrl.replace("https://", "wss://")}/event/v2/bot/pull`;

      this.ws = new WebSocket(wsUrl, {
        headers: {
          Authorization: `Bearer ${this.tenantAccessToken}`,
        },
      });

      this.ws.on("open", () => {
        logInfo("FeishuClient", "WebSocket connected");
        this.startHeartbeat();
        resolve();
      });

      this.ws.on("message", (data: Buffer) => {
        this.handleMessage(data);
      });

      this.ws.on("error", (error) => {
        logError("FeishuClient", "WebSocket error", { error: String(error) });
        this.emit("error", error);
      });

      this.ws.on("close", () => {
        logInfo("FeishuClient", "WebSocket closed, reconnecting...");
        setTimeout(() => this.startWebSocket(), 5000);
      });
    });
  }

  private startHeartbeat(): void {
    this.heartbeatInterval = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: "heartbeat" }));
      }
    }, 30000);
  }

  private handleMessage(data: Buffer): void {
    try {
      const event = JSON.parse(data.toString()) as FeishuEvent;

      if (event.type === "event_callback" && event.event) {
        const messageEvent = event.event as FeishuMessageEvent;
        if (messageEvent.msg_type === "text") {
          this.emit("message", messageEvent);
        }
      }
    } catch (error) {
      logError("FeishuClient", "Failed to parse message", {
        error: String(error),
      });
    }
  }

  async sendPrivateMessage(
    openId: string,
    content: string,
    msgId?: string,
  ): Promise<string | null> {
    try {
      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=open_id`,
        {
          receive_id: openId,
          msg_type: "text",
          content: JSON.stringify({ text: content }),
        },
        {
          headers: {
            Authorization: `Bearer ${this.tenantAccessToken}`,
            "Content-Type": "application/json",
          },
        },
      );

      if (response.data.code !== 0) {
        logError("FeishuClient", "Failed to send message", {
          code: response.data.code,
          msg: response.data.msg,
        });
        return null;
      }

      logInfo("FeishuClient", "Private message sent", {
        openId,
        messageId: response.data.data?.message_id,
        replyTo: msgId || "none",
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError("FeishuClient", "Failed to send private message", {
        error: String(error),
      });
      return null;
    }
  }

  async sendGroupMessage(
    chatId: string,
    content: string,
    msgId?: string,
  ): Promise<string | null> {
    try {
      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=chat_id`,
        {
          receive_id: chatId,
          msg_type: "text",
          content: JSON.stringify({ text: content }),
        },
        {
          headers: {
            Authorization: `Bearer ${this.tenantAccessToken}`,
            "Content-Type": "application/json",
          },
        },
      );

      if (response.data.code !== 0) {
        logError("FeishuClient", "Failed to send group message", {
          code: response.data.code,
          msg: response.data.msg,
        });
        return null;
      }

      logInfo("FeishuClient", "Group message sent", {
        chatId,
        messageId: response.data.data?.message_id,
        replyTo: msgId || "none",
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError("FeishuClient", "Failed to send group message", {
        error: String(error),
      });
      return null;
    }
  }

  async sendRichTextMessage(
    receiveId: string,
    receiveIdType: "open_id" | "chat_id",
    title: string,
    content: string,
  ): Promise<string | null> {
    try {
      const richContent = [[{ tag: "text", text: content }]];

      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=${receiveIdType}`,
        {
          receive_id: receiveId,
          msg_type: "post",
          content: JSON.stringify({
            zh_cn: {
              title: title,
              content: richContent,
            },
          }),
        },
        {
          headers: {
            Authorization: `Bearer ${this.tenantAccessToken}`,
            "Content-Type": "application/json",
          },
        },
      );

      if (response.data.code !== 0) {
        logError("FeishuClient", "Failed to send rich text", {
          code: response.data.code,
          msg: response.data.msg,
        });
        return null;
      }

      return response.data.data?.message_id || null;
    } catch (error) {
      logError("FeishuClient", "Failed to send rich text message", {
        error: String(error),
      });
      return null;
    }
  }
}
```

**Step 2: 安装WebSocket依赖**

Run: `cd gateway && npm install ws @types/ws`
Expected: 依赖安装成功

---

### Task 3: 实现飞书Channel封装

**Files:**

- Create: `gateway/src/channels/feishu/index.ts`

**Step 1: 实现Channel封装类**

```typescript
// gateway/src/channels/feishu/index.ts
import { v4 as uuidv4 } from "uuid";
import { FeishuClient } from "./client.js";
import { FeishuConfig, FeishuMessageEvent, UnifiedMessage } from "./types.js";

const HELP_TEXT = `可用指令：

/help - 显示帮助信息
/status - 查看系统状态
/daily - 手动触发日报

提示：直接发送消息即可与我对话`;

export class FeishuChannel {
  private client: FeishuClient;
  private config: FeishuConfig;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;

  constructor(config: FeishuConfig) {
    this.config = config;
    this.client = new FeishuClient(config);
  }

  async connect(): Promise<void> {
    await this.client.connect();
    this.client.on("message", (event: FeishuMessageEvent) => {
      const unified = this.normalize(event);
      if (this.messageHandler) {
        this.messageHandler(unified);
      }
    });
  }

  onMessage(handler: (msg: UnifiedMessage) => void): void {
    this.messageHandler = handler;
  }

  async sendMessage(
    targetId: string,
    targetType: "private" | "group",
    content: string,
  ): Promise<string | null> {
    if (content === "/help" || content === "/帮助") {
      content = HELP_TEXT;
    }

    if (targetType === "private") {
      return await this.client.sendPrivateMessage(targetId, content);
    } else {
      return await this.client.sendGroupMessage(targetId, content);
    }
  }

  async sendRichText(
    targetId: string,
    targetType: "private" | "group",
    title: string,
    content: string,
  ): Promise<string | null> {
    const receiveIdType = targetType === "private" ? "open_id" : "chat_id";
    return await this.client.sendRichTextMessage(
      targetId,
      receiveIdType,
      title,
      content,
    );
  }

  private normalize(event: FeishuMessageEvent): UnifiedMessage {
    let content = "";
    try {
      const parsed = JSON.parse(event.content);
      content = parsed.text || event.content;
    } catch {
      content = event.content;
    }

    // 移除@提及
    if (event.mentions) {
      for (const mention of event.mentions) {
        content = content.replace(mention.key, "").trim();
      }
    }

    return {
      id: event.message_id || uuidv4(),
      platform: "feishu",
      type: "text",
      sender: {
        id: event.sender.sender_id.open_id,
        name: event.sender.sender_id.open_id,
      },
      chat: {
        id:
          event.chat_type === "p2p"
            ? event.sender.sender_id.open_id
            : event.chat_id,
        type: event.chat_type === "p2p" ? "private" : "group",
      },
      content: content,
      raw: event,
      timestamp: parseInt(event.create_time),
    };
  }
}
```

---

### Task 4: 更新配置文件

**Files:**

- Modify: `config.yaml`
- Modify: `gateway/src/config.ts`

**Step 1: 更新config.yaml添加飞书配置**

```yaml
# 在 channels 部分添加
channels:
  qq-official:
    enabled: true
    appId: ""
    appSecret: ""
    trigger:
      group:
        at: true
        keyword: ["/"]
      private:
        enabled: true
  feishu:
    enabled: true
    appId: "YOUR_FEISHU_APP_ID" # 请替换为实际的App ID
    appSecret: "YOUR_FEISHU_APP_SECRET" # 请替换为实际的App Secret
    domain: "feishu" # feishu 或 lark
    dailyReport:
      enabled: true
      targetUserId: "YOUR_OPEN_ID" # 请替换为接收日报的用户Open ID
      schedule: "0 8 * * *" # 每天8:00
```

**Step 2: 更新gateway/src/config.ts**

```typescript
// 在 Config 接口中添加
export interface FeishuChannelConfig {
  enabled: boolean;
  appId: string;
  appSecret: string;
  domain?: "feishu" | "lark";
  dailyReport?: {
    enabled: boolean;
    targetUserId: string;
    schedule: string;
  };
}

export interface Config {
  gateway: GatewayConfig;
  runner: RunnerConfig;
  channels: {
    "qq-official": QQOfficialChannelConfig;
    feishu: FeishuChannelConfig;
  };
}

// 在 loadConfig 函数中添加环境变量覆盖
const envFeishuAppId = process.env.FEISHU_APP_ID;
const envFeishuAppSecret = process.env.FEISHU_APP_SECRET;

if (envFeishuAppId) {
  config.channels.feishu.appId = envFeishuAppId;
}
if (envFeishuAppSecret) {
  config.channels.feishu.appSecret = envFeishuAppSecret;
}
```

---

### Task 5: 更新Router支持飞书

**Files:**

- Modify: `gateway/src/core/router.ts`

**Step 1: 导入并初始化飞书Channel**

```typescript
// gateway/src/core/router.ts
import { RpcClient } from "./rpc.js";
import { QQOfficialChannel } from "../channels/qq-official/index.js";
import { FeishuChannel } from "../channels/feishu/index.js";
import { loadConfig } from "../config.js";
import { logInfo, logError } from "../utils/logger.js";

let rpcClient: RpcClient;
let qqChannel: QQOfficialChannel;
let feishuChannel: FeishuChannel | null = null;

export async function initRouter(): Promise<void> {
  const config = loadConfig();

  rpcClient = new RpcClient(config.runner.host, config.runner.port);
  await rpcClient.connect();
  logInfo("Router", "RPC connected to Runner", {
    host: config.runner.host,
    port: config.runner.port,
  });

  // 初始化QQ频道
  if (config.channels["qq-official"]?.enabled) {
    qqChannel = new QQOfficialChannel(config.channels["qq-official"]);
    qqChannel.onMessage(async (msg) => {
      await handleMessage(msg, "qq");
    });
    await qqChannel.connect();
  }

  // 初始化飞书频道
  if (config.channels.feishu?.enabled) {
    feishuChannel = new FeishuChannel(config.channels.feishu);
    feishuChannel.onMessage(async (msg) => {
      await handleMessage(msg, "feishu");
    });
    await feishuChannel.connect();
    logInfo("Router", "Feishu channel connected");
  }
}

export async function handleMessage(
  message: any,
  platform: "qq" | "feishu" = "qq",
): Promise<void> {
  try {
    logInfo("Router", "Processing message", {
      platform,
      chat_type: message.chat.type,
      chat_id: message.chat.id,
      content_preview: message.content.substring(0, 50),
    });

    const response = await rpcClient.sendMessage(
      message.content,
      [],
      message.chat.id,
      message.chat.type,
      message.platform,
    );

    logInfo("Router", "Sending response", {
      platform,
      chat_type: message.chat.type,
      response_length: response.length,
    });

    if (platform === "qq") {
      await qqChannel.sendMessage(
        message.chat.id,
        message.chat.type,
        response,
        message.msgId,
        message.eventId,
      );
    } else if (platform === "feishu" && feishuChannel) {
      await feishuChannel.sendMessage(
        message.chat.id,
        message.chat.type,
        response,
      );
    }
  } catch (error) {
    logError("Router", "Handle message error", {
      platform,
      error: String(error),
      chat_type: message.chat.type,
    });
  }
}

// 导出飞书频道供日报功能使用
export function getFeishuChannel(): FeishuChannel | null {
  return feishuChannel;
}
```

---

## 模块二：Tavily MCP集成

### Task 6: 创建工具基类和Tavily工具

**Files:**

- Create: `runner/src/tools/base.py`
- Create: `runner/src/tools/schema.py`
- Create: `runner/src/tools/tavily.py`

**Step 0: 创建工具基类和Schema定义**

```python
# runner/src/tools/schema.py
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum


class ToolCategory(Enum):
    NETWORK = "network"
    FILE = "file"
    SYSTEM = "system"
    UTILITY = "utility"


@dataclass
class ToolParameter:
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None


@dataclass
class ToolSchema:
    name: str
    description: str
    parameters: List[ToolParameter]
    category: ToolCategory = ToolCategory.UTILITY


@dataclass
class ToolResult:
    success: bool
    output: str
    error: str = ""
    data: Optional[Dict[str, Any]] = None
```

```python
# runner/src/tools/base.py
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from .schema import ToolSchema, ToolResult


class BaseTool(ABC):
    @property
    @abstractmethod
    def schema(self) -> ToolSchema:
        pass

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        pass

    def to_openai_tool(self) -> Dict[str, Any]:
        params = {}
        required = []
        for p in self.schema.parameters:
            params[p.name] = {
                "type": p.type,
                "description": p.description
            }
            if p.default is not None:
                params[p.name]["default"] = p.default
            if p.required:
                required.append(p.name)

        return {
            "type": "function",
            "function": {
                "name": self.schema.name,
                "description": self.schema.description,
                "parameters": {
                    "type": "object",
                    "properties": params,
                    "required": required
                }
            }
        }
```

**Step 1: 实现Tavily搜索工具**

```python
# runner/src/tools/tavily.py
import aiohttp
from typing import Optional, Dict, Any, List
from .base import BaseTool
from .schema import ToolSchema, ToolResult, ToolParameter, ToolCategory


class TavilySearchTool(BaseTool):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.tavily.com"

    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="tavily_search",
            description="使用Tavily搜索AI领域的最新资讯和热点事件。参数: query - 搜索关键词, max_results - 最大结果数(默认5)",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="搜索关键词，如'AI news', '人工智能热点', 'GPT最新动态'"
                ),
                ToolParameter(
                    name="max_results",
                    type="integer",
                    description="返回结果数量，默认5",
                    required=False,
                    default=5
                )
            ],
            category=ToolCategory.NETWORK
        )

    async def execute(self, query: str, max_results: int = 5) -> ToolResult:
        try:
            async with aiohttp.ClientSession() as session:
                payload = {
                    "api_key": self.api_key,
                    "query": query,
                    "max_results": max_results,
                    "search_depth": "basic",
                    "include_answer": True,
                    "include_raw_content": False,
                }

                async with session.post(
                    f"{self.base_url}/search",
                    json=payload
                ) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        return ToolResult(
                            success=False,
                            output="",
                            error=f"Tavily API error: {resp.status} - {error_text}"
                        )

                    data = await resp.json()
                    results = data.get("results", [])
                    answer = data.get("answer", "")

                    output_lines = [f"搜索结果: {query}", ""]

                    if answer:
                        output_lines.append(f"摘要: {answer}")
                        output_lines.append("")

                    for i, item in enumerate(results[:max_results], 1):
                        output_lines.append(f"{i}. {item.get('title', 'No title')}")
                        output_lines.append(f"   来源: {item.get('url', '')}")
                        output_lines.append(f"   内容: {item.get('content', '')[:200]}...")
                        output_lines.append("")

                    return ToolResult(
                        success=True,
                        output="\n".join(output_lines),
                        data={"results": results, "answer": answer}
                    )

        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Tavily搜索失败: {str(e)}"
            )


class TavilyNewsTool(BaseTool):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.tavily.com"

    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="tavily_news",
            description="获取AI领域每日新闻和热点。参数: topic - 主题(默认'AI'), days - 天数(默认1)",
            parameters=[
                ToolParameter(
                    name="topic",
                    type="string",
                    description="新闻主题，如'AI', '人工智能', 'GPT', '机器学习'",
                    required=False,
                    default="AI"
                ),
                ToolParameter(
                    name="days",
                    type="integer",
                    description="获取最近几天的新闻，默认1天",
                    required=False,
                    default=1
                )
            ],
            category=ToolCategory.NETWORK
        )

    async def execute(self, topic: str = "AI", days: int = 1) -> ToolResult:
        try:
            async with aiohttp.ClientSession() as session:
                query = f"{topic} latest news updates {days} day"

                payload = {
                    "api_key": self.api_key,
                    "query": query,
                    "max_results": 10,
                    "search_depth": "advanced",
                    "include_answer": True,
                    "include_raw_content": False,
                    "days": days,
                }

                async with session.post(
                    f"{self.base_url}/search",
                    json=payload
                ) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        return ToolResult(
                            success=False,
                            output="",
                            error=f"Tavily API error: {resp.status}"
                        )

                    data = await resp.json()
                    results = data.get("results", [])
                    answer = data.get("answer", "")

                    return ToolResult(
                        success=True,
                        output="",
                        data={"results": results, "answer": answer, "topic": topic}
                    )

        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"获取新闻失败: {str(e)}"
            )


__all__ = ["TavilySearchTool", "TavilyNewsTool"]
```

---

### Task 7: 注册Tavily工具

**Files:**

- Modify: `runner/src/tools/__init__.py`
- Modify: `runner/src/tools/registry.py`

**Step 1: 更新tools/**init**.py**

```python
# 在 create_default_registry 函数中添加
from .tavily import TavilySearchTool, TavilyNewsTool

def create_default_registry(config: dict = None) -> ToolRegistry:
    config = config or {}
    # ... 现有代码 ...

    # 注册Tavily工具
    tavily_api_key = config.get("services", {}).get("tavily", {}).get("api_key", "")
    if tavily_api_key:
        registry.register(TavilySearchTool(tavily_api_key))
        registry.register(TavilyNewsTool(tavily_api_key))
        log_info("Tools", "Tavily tools registered")

    return registry
```

**Step 2: 更新config.yaml**

```yaml
# 在 services 部分添加
services:
  amap:
    enabled: true
    apiKey: ""
  tavily:
    enabled: true
    api_key: "YOUR_TAVILY_API_KEY" # 请替换为实际的Tavily API Key
```

---

## 模块三：AI每日日报功能

### Task 8: 创建服务基类和日报生成服务

**Files:**

- Create: `runner/src/services/base.py`
- Create: `runner/src/services/daily_report.py`

**Step 0: 创建服务基类**

```python
# runner/src/services/base.py
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseService(ABC):
    name: str = "base_service"
    version: str = "1.0.0"

    @abstractmethod
    async def initialize(self) -> None:
        pass

    @abstractmethod
    async def shutdown(self) -> None:
        pass

    def get_info(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version
        }
```

**Step 1: 实现日报生成服务**

```python
# runner/src/services/daily_report.py
import asyncio
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass

from .base import BaseService
from ..utils import log_info, log_error


@dataclass
class DailyReport:
    date: str
    title: str
    ai_news: list
    hot_topics: list
    summary: str
    tips: str


class DailyReportService(BaseService):
    name = "daily_report"
    version = "1.0.0"

    def __init__(self, tavily_tool, llm_gateway=None):
        super().__init__()
        self.tavily_tool = tavily_tool
        self.llm_gateway = llm_gateway

    async def initialize(self) -> None:
        log_info("DailyReportService", "Service initialized")

    async def shutdown(self) -> None:
        log_info("DailyReportService", "Service shutdown")

    async def generate_report(self) -> DailyReport:
        log_info("DailyReportService", "Generating daily report")

        # 获取AI新闻
        news_result = await self.tavily_tool.execute(
            query="AI artificial intelligence latest news today",
            max_results=5
        )

        ai_news = []
        if news_result.success and news_result.data:
            for item in news_result.data.get("results", [])[:5]:
                ai_news.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "summary": item.get("content", "")[:150] if item.get("content") else ""
                })

        # 获取热点话题
        hot_result = await self.tavily_tool.execute(
            query="AI GPT LLM trending topics breakthrough",
            max_results=5
        )

        hot_topics = []
        if hot_result.success and hot_result.data:
            for item in hot_result.data.get("results", [])[:5]:
                hot_topics.append({
                    "title": item.get("title", ""),
                    "summary": item.get("content", "")[:100] if item.get("content") else ""
                })

        # 生成摘要
        summary = await self._generate_summary(ai_news, hot_topics)

        # 生成每日寄语
        tips = await self._generate_tips()

        return DailyReport(
            date=datetime.now().strftime("%Y年%m月%d日"),
            title="AI每日日报",
            ai_news=ai_news,
            hot_topics=hot_topics,
            summary=summary,
            tips=tips
        )

    async def _generate_summary(self, news: list, topics: list) -> str:
        if not news and not topics:
            return "今日暂无重要AI资讯。"

        # 简单摘要生成
        if news:
            return f"今日AI领域共{len(news)}条重要资讯，涵盖大模型、机器学习等热门方向。"
        return "今日AI领域动态平稳，持续关注中。"

    async def _generate_tips(self) -> str:
        tips_list = [
            "💡 每天学习一个AI概念，积少成多。",
            "🚀 AI时代，持续学习是最好的投资。",
            "📚 今日事今日毕，效率提升从现在开始。",
            "🎯 专注目标，AI助你事半功倍。",
            "🌟 保持好奇心，探索AI的无限可能。",
        ]
        import random
        return random.choice(tips_list)

    def format_report(self, report: DailyReport) -> str:
        lines = [
            f"📰 {report.title}",
            f"📅 {report.date}",
            "",
            "━━━━━━━━━━━━━━━━━━━━",
            "",
            "🔥 AI热点资讯",
            "",
        ]

        for i, item in enumerate(report.ai_news[:5], 1):
            lines.append(f"{i}. {item['title']}")
            if item['summary']:
                lines.append(f"   {item['summary']}...")
            lines.append("")

        lines.extend([
            "━━━━━━━━━━━━━━━━━━━━",
            "",
            "📈 今日热点话题",
            "",
        ])

        for i, item in enumerate(report.hot_topics[:3], 1):
            lines.append(f"{i}. {item['title']}")
            lines.append("")

        lines.extend([
            "━━━━━━━━━━━━━━━━━━━━",
            "",
            f"📝 今日摘要: {report.summary}",
            "",
            f"{report.tips}",
            "",
            "🤖 ClawChat AI助手 为您服务",
        ])

        return "\n".join(lines)
```

---

### Task 9: 创建定时任务调度器

**Files:**

- Create: `runner/src/services/scheduler.py`

**Step 1: 实现定时任务调度器**

```python
# runner/src/services/scheduler.py
import asyncio
from datetime import datetime
from typing import Callable, Dict, Any, Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .base import BaseService
from ..utils import log_info, log_error


class SchedulerService(BaseService):
    name = "scheduler"
    version = "1.0.0"

    def __init__(self):
        super().__init__()
        self.scheduler = AsyncIOScheduler()
        self._jobs: Dict[str, str] = {}

    async def initialize(self) -> None:
        self.scheduler.start()
        log_info("SchedulerService", "Scheduler started")

    async def shutdown(self) -> None:
        self.scheduler.shutdown(wait=False)
        log_info("SchedulerService", "Scheduler stopped")

    def add_daily_job(
        self,
        job_id: str,
        job_func: Callable,
        hour: int = 8,
        minute: int = 0,
        **kwargs
    ) -> None:
        trigger = CronTrigger(hour=hour, minute=minute)
        self.scheduler.add_job(
            job_func,
            trigger=trigger,
            id=job_id,
            kwargs=kwargs,
            replace_existing=True
        )
        self._jobs[job_id] = f"{hour:02d}:{minute:02d}"
        log_info("SchedulerService", f"Daily job added", {
            "job_id": job_id,
            "schedule": f"{hour:02d}:{minute:02d}"
        })

    def add_cron_job(
        self,
        job_id: str,
        job_func: Callable,
        cron_expr: str,
        **kwargs
    ) -> None:
        parts = cron_expr.split()
        if len(parts) == 5:
            trigger = CronTrigger(
                minute=parts[0],
                hour=parts[1],
                day=parts[2],
                month=parts[3],
                day_of_week=parts[4]
            )
        else:
            raise ValueError(f"Invalid cron expression: {cron_expr}")

        self.scheduler.add_job(
            job_func,
            trigger=trigger,
            id=job_id,
            kwargs=kwargs,
            replace_existing=True
        )
        self._jobs[job_id] = cron_expr
        log_info("SchedulerService", f"Cron job added", {
            "job_id": job_id,
            "schedule": cron_expr
        })

    def remove_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            self.scheduler.remove_job(job_id)
            del self._jobs[job_id]
            log_info("SchedulerService", f"Job removed", {"job_id": job_id})
            return True
        return False

    def list_jobs(self) -> Dict[str, str]:
        return self._jobs.copy()

    async def run_job_now(self, job_id: str) -> bool:
        job = self.scheduler.get_job(job_id)
        if job:
            await job.func(**job.kwargs)
            return True
        return False


__all__ = ["SchedulerService"]
```

---

### Task 10: 集成日报功能到Runner

**Files:**

- Modify: `runner/src/main.py`
- Modify: `runner/src/agent/runner.py`

**Step 1: 更新main.py集成日报功能**

```python
# runner/src/main.py 中添加
from src.services.scheduler import SchedulerService
from src.services.daily_report import DailyReportService
from src.tools.tavily import TavilySearchTool

async def main():
    config = load_config()
    # ... 现有初始化代码 ...

    # 初始化Tavily工具
    tavily_config = config.get("services", {}).get("tavily", {})
    tavily_tool = None
    if tavily_config.get("enabled") and tavily_config.get("api_key"):
        tavily_tool = TavilySearchTool(tavily_config["api_key"])
        tools.register(tavily_tool)
        log_info("Runner", "Tavily tool registered")

    # 初始化日报服务
    scheduler = None
    daily_report_config = config.get("channels", {}).get("feishu", {}).get("dailyReport", {})
    if daily_report_config.get("enabled") and tavily_tool:
        from src.services.daily_report import DailyReportService
        from src.services.scheduler import SchedulerService

        scheduler = SchedulerService()
        await scheduler.initialize()

        daily_report_service = DailyReportService(tavily_tool, llm)

        # 添加日报定时任务
        schedule = daily_report_config.get("schedule", "0 8 * * *")
        parts = schedule.split()
        hour = int(parts[1]) if len(parts) > 1 else 8
        minute = int(parts[0]) if len(parts) > 0 else 0

        async def send_daily_report():
            report = await daily_report_service.generate_report()
            content = daily_report_service.format_report(report)
            # 通过RPC发送到Gateway，再推送到飞书
            # 这里需要实现RPC调用
            log_info("Runner", "Daily report generated", {"date": report.date})

        scheduler.add_daily_job("daily_report", send_daily_report, hour, minute)
        log_info("Runner", "Daily report scheduled", {"schedule": f"{hour:02d}:{minute:02d}"})

    # ... 其余代码 ...
```

---

### Task 11: 实现日报推送机制

**Files:**

- Create: `runner/src/services/push_service.py`

**Step 1: 实现推送服务**

```python
# runner/src/services/push_service.py
import asyncio
from typing import Optional
from .base import BaseService
from ..utils import log_info, log_error


class PushService(BaseService):
    name = "push_service"
    version = "1.0.0"

    def __init__(self, rpc_client=None):
        super().__init__()
        self.rpc_client = rpc_client

    async def initialize(self) -> None:
        log_info("PushService", "Service initialized")

    async def shutdown(self) -> None:
        log_info("PushService", "Service shutdown")

    async def push_to_feishu(self, user_id: str, content: str, title: str = "") -> bool:
        if not self.rpc_client:
            log_error("PushService", "RPC client not configured")
            return False

        try:
            result = await self.rpc_client.call(
                "push_message",
                {
                    "platform": "feishu",
                    "target_id": user_id,
                    "target_type": "private",
                    "content": content,
                    "title": title
                }
            )
            log_info("PushService", "Message pushed to Feishu", {"user_id": user_id})
            return result.get("success", False)
        except Exception as e:
            log_error("PushService", "Failed to push message", {"error": str(e)})
            return False


__all__ = ["PushService"]
```

---

## 模块四：测试与验证

### Task 12: 创建测试文件

**Files:**

- Create: `runner/tests/test_feishu_channel.py`
- Create: `runner/tests/test_tavily.py`
- Create: `runner/tests/test_daily_report.py`

**Step 1: 创建飞书Channel测试**

```python
# runner/tests/test_feishu_channel.py
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import json

class TestFeishuClient:
    @pytest.mark.asyncio
    async def test_feishu_client_connect(self):
        with patch('gateway.src.channels.feishu.client.WebSocket') as mock_ws:
            mock_ws_instance = MagicMock()
            mock_ws.return_value = mock_ws_instance
            mock_ws_instance.readyState = 1

            from gateway.src.channels.feishu.client import FeishuClient
            from gateway.src.channels.feishu.types import FeishuConfig

            config = FeishuConfig(
                enabled=True,
                appId="test_app_id",
                appSecret="test_app_secret"
            )
            client = FeishuClient(config)
            assert client is not None

    @pytest.mark.asyncio
    async def test_feishu_send_message(self):
        with patch('gateway.src.channels.feishu.client.axios') as mock_axios:
            mock_response = MagicMock()
            mock_response.data = {
                "code": 0,
                "msg": "success",
                "data": {
                    "message_id": "msg_123",
                    "create_time": "1234567890"
                }
            }
            mock_axios.post = AsyncMock(return_value=mock_response)

            from gateway.src.channels.feishu.client import FeishuClient
            from gateway.src.channels.feishu.types import FeishuConfig

            config = FeishuConfig(
                enabled=True,
                appId="test_app_id",
                appSecret="test_app_secret"
            )
            client = FeishuClient(config)
            client.tenantAccessToken = "test_token"

            result = await client.sendPrivateMessage("test_open_id", "Hello World")
            assert result == "msg_123"

    @pytest.mark.asyncio
    async def test_feishu_normalize_message(self):
        from gateway.src.channels.feishu.index import FeishuChannel
        from gateway.src.channels.feishu.types import FeishuConfig, FeishuMessageEvent

        config = FeishuConfig(
            enabled=True,
            appId="test_app_id",
            appSecret="test_app_secret"
        )
        channel = FeishuChannel(config)

        event = FeishuMessageEvent(
            type="message",
            message_id="msg_123",
            chat_id="chat_456",
            chat_type="p2p",
            sender={
                "sender_id": {
                    "open_id": "ou_123",
                    "union_id": "on_123"
                },
                "sender_type": "user",
                "tenant_key": "tenant_123"
            },
            create_time="1234567890",
            msg_type="text",
            content=json.dumps({"text": "Hello"})
        )

        unified = channel.normalize(event)
        assert unified.platform == "feishu"
        assert unified.content == "Hello"
        assert unified.sender.id == "ou_123"
```

**Step 2: 创建Tavily测试**

```python
# runner/tests/test_tavily.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.tools.tavily import TavilySearchTool, TavilyNewsTool

class TestTavilySearchTool:
    @pytest.mark.asyncio
    async def test_tavily_search_schema(self):
        tool = TavilySearchTool(api_key="test_key")
        schema = tool.schema
        assert schema.name == "tavily_search"
        assert len(schema.parameters) == 2
        assert schema.parameters[0].name == "query"
        assert schema.parameters[0].required == True

    @pytest.mark.asyncio
    async def test_tavily_search_execute_success(self):
        tool = TavilySearchTool(api_key="test_key")

        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "results": [
                {
                    "title": "AI News Today",
                    "url": "https://example.com/ai-news",
                    "content": "Latest AI developments..."
                }
            ],
            "answer": "AI is advancing rapidly"
        })

        with patch('aiohttp.ClientSession') as mock_session:
            mock_session_instance = MagicMock()
            mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
            mock_session_instance.__aexit__ = AsyncMock(return_value=None)
            mock_session_instance.post = AsyncMock(return_value=mock_response)

            result = await tool.execute(query="AI news", max_results=5)

            assert result.success == True
            assert "AI News Today" in result.output

    @pytest.mark.asyncio
    async def test_tavily_search_execute_failure(self):
        tool = TavilySearchTool(api_key="test_key")

        mock_response = MagicMock()
        mock_response.status = 401
        mock_response.text = AsyncMock(return_value="Unauthorized")

        with patch('aiohttp.ClientSession') as mock_session:
            mock_session_instance = MagicMock()
            mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
            mock_session_instance.__aexit__ = AsyncMock(return_value=None)
            mock_session_instance.post = AsyncMock(return_value=mock_response)

            result = await tool.execute(query="AI news", max_results=5)

            assert result.success == False
            assert "401" in result.error


class TestTavilyNewsTool:
    @pytest.mark.asyncio
    async def test_tavily_news_schema(self):
        tool = TavilyNewsTool(api_key="test_key")
        schema = tool.schema
        assert schema.name == "tavily_news"
        assert schema.parameters[0].default == "AI"

    @pytest.mark.asyncio
    async def test_tavily_news_execute(self):
        tool = TavilyNewsTool(api_key="test_key")

        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "results": [
                {
                    "title": "GPT-5 Released",
                    "url": "https://example.com/gpt5",
                    "content": "OpenAI announces GPT-5..."
                }
            ],
            "answer": "Major AI news today"
        })

        with patch('aiohttp.ClientSession') as mock_session:
            mock_session_instance = MagicMock()
            mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
            mock_session_instance.__aexit__ = AsyncMock(return_value=None)
            mock_session_instance.post = AsyncMock(return_value=mock_response)

            result = await tool.execute(topic="GPT", days=1)

            assert result.success == True
            assert result.data["topic"] == "GPT"
```

**Step 3: 创建日报测试**

```python
# runner/tests/test_daily_report.py
import pytest
from unittest.mock import Mock, AsyncMock
from src.services.daily_report import DailyReportService, DailyReport

@pytest.mark.asyncio
async def test_generate_report():
    mock_tavily = Mock()
    mock_tavily.execute = AsyncMock(return_value=Mock(
        success=True,
        data={"results": [{"title": "Test", "content": "Test content"}]}
    ))

    service = DailyReportService(mock_tavily)
    report = await service.generate_report()

    assert report.date is not None
    assert report.title == "AI每日日报"

def test_format_report():
    report = DailyReport(
        date="2024年1月1日",
        title="AI每日日报",
        ai_news=[{"title": "Test News", "summary": "Test"}],
        hot_topics=[{"title": "Test Topic", "summary": "Test"}],
        summary="Test summary",
        tips="Test tips"
    )

    service = DailyReportService(None)
    formatted = service.format_report(report)

    assert "AI每日日报" in formatted
    assert "2024年1月1日" in formatted
```

---

## 模块五：环境配置

### Task 13: 更新.env.example

**Files:**

- Modify: `.env.example`

**Step 1: 添加飞书和Tavily配置**

```bash
# .env.example

# LLM配置
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
DEEPSEEK_API_KEY=your_deepseek_api_key

# QQ机器人配置
QQ_OFFICIAL_APP_ID=your_qq_app_id
QQ_OFFICIAL_APP_SECRET=your_qq_app_secret

# 飞书机器人配置
FEISHU_APP_ID=your_feishu_app_id
FEISHU_APP_SECRET=your_feishu_app_secret

# Tavily API配置
TAVILY_API_KEY=your_tavily_api_key

# 高德地图配置
AMAP_API_KEY=your_amap_api_key
AMAP_ENABLED=true
```

---

### Task 14: 安装依赖

**Files:**

- Modify: `gateway/package.json`
- Modify: `runner/pyproject.toml`

**Step 1: 更新gateway依赖**

```bash
cd gateway
npm install ws @types/ws
```

**Step 2: 更新runner依赖**

```bash
cd runner
pip install apscheduler
```

---

## 验证清单

| 验证项                | 验证方法                                            | 预期结果                   |
| --------------------- | --------------------------------------------------- | -------------------------- |
| 飞书WebSocket连接成功 | 检查Gateway日志，确认"Feishu channel connected"消息 | 连接状态正常，无错误日志   |
| 飞书消息收发正常      | 在飞书中发送测试消息，验证机器人回复                | 消息正常接收和响应         |
| Tavily API调用成功    | 执行`tavily_search`工具，检查返回结果               | 返回有效搜索结果           |
| 日报内容生成正确      | 手动触发日报生成，检查内容格式                      | 包含AI新闻、热点话题、摘要 |
| 定时任务触发准确      | 检查APScheduler日志，确认任务按计划执行             | 在指定时间触发日报生成     |
| 消息推送成功          | 检查飞书用户是否收到日报消息                        | 用户收到完整日报内容       |
| 错误处理完善          | 模拟API失败场景，检查错误日志                       | 错误被正确捕获和记录       |
| 日志记录完整          | 检查各模块日志输出                                  | 关键操作均有日志记录       |

---

## 执行说明

本计划文档已完整定义了飞书机器人与AI日报功能的实现方案。执行时请按以下顺序进行：

1. **模块一（Task 1-5）**：实现飞书Channel，建立消息收发基础
2. **模块二（Task 6-7）**：集成Tavily MCP工具，提供资讯搜索能力
3. **模块三（Task 8-11）**：实现日报服务和定时调度
4. **模块四（Task 12）**：编写测试用例验证功能
5. **模块五（Task 13-14）**：配置环境和安装依赖

每个Task包含详细的代码实现和验证步骤，可逐步执行并验证。

---

**文档版本**: v1.0  
**创建日期**: 2026-02-22  
**最后更新**: 2026-02-22
