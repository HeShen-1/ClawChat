# ClawChat QQ Agent 设计文档

> 版本: v1.0
> 创建时间: 2026-02-14

## 1. 项目概述

### 1.1 目标

构建一个基于 OpenClaw 架构的多渠道 AI Agent 基础设施，MVP 阶段聚焦 QQ 渠道，实现：
- QQ 群聊和私聊消息接入
- AI 对话能力（全功能）
- 基础记忆系统
- 安全可控的工具执行

### 1.2 设计原则

| 原则 | 说明 |
|------|------|
| **渐进增强** | MVP 聚焦核心功能，后续迭代扩展 |
| **简单可靠** | 减少依赖，降低复杂度 |
| **安全优先** | 严格的安全边界设计 |
| **可扩展** | 清晰的接口，方便后续接入新渠道 |

---

## 2. 系统架构

### 2.1 整体架构

```mermaid
flowchart TB
    subgraph QQ["QQ 客户端"]
        QQG["QQ 群"]
        QQP["QQ 私聊"]
    end

    subgraph Gateway["Gateway 网关 (Node.js)"]
        QQCH["QQ 适配器"]
        WS["WebSocket Server<br/>:18789"]
        HTTP["HTTP API<br/>:18793"]
        ROUTE["消息路由"]
        SESSION["会话管理"]
        RPC["RPC Client"]
    end

    subgraph Runner["Agent Runner (Python)"]
        AR["Agent 循环"]
        LLM["LLM 调用"]
        TOOLS["工具系统"]
        MEM["记忆系统"]
    end

    QQ --> QQCH
    QQCH --> ROUTE
    ROUTE --> SESSION
    SESSION --> RPC
    RPC --> WS
    WS --> AR
    AR --> LLM
    AR --> TOOLS
    AR --> MEM
```

### 2.2 组件职责

| 组件 | 职责 |
|------|------|
| **Gateway** | QQ 连接管理、消息协议适配、路由、会话管理、RPC 调度 |
| **Runner** | LLM 调用、Prompt 组装、工具执行、记忆管理 |
| **QQ 适配器** | OneBot 协议解析、消息收发 |
| **工具系统** | 文件读写、Bash 执行、浏览器控制 |
| **记忆系统** | 会话上下文存储、检索 |

### 2.3 通信协议

Gateway ↔ Runner 使用 **WebSocket + JSON-RPC**：

| 方面 | 设计 |
|------|------|
| 协议 | WebSocket |
| 端口 | 18789 (loopback) |
| 格式 | JSON-RPC 2.0 |
| 方向 | Gateway → Runner (请求), Runner → Gateway (响应/推送) |

---

## 3. QQ 接入设计

### 3.1 技术选型

| 组件 | 技术 | 理由 |
|------|------|------|
| QQ 协议 | OneBot v11 | 社区标准，生态成熟 |
| 客户端 | NapCat | Windows/Mac 支持，WebSocket 直连 |

### 3.2 消息格式

统一消息格式：

```typescript
interface UnifiedMessage {
  id: string;                    // 唯一标识 (uuid)
  platform: 'qq';                // 平台标识
  type: 'text' | 'image' | 'file' | 'voice';
  sender: {
    id: string;                 // QQ 号
    name: string;               // 昵称
    groupId?: string;           // 群号（群消息时）
  };
  chat: {
    id: string;                 // 私聊: user_id, 群聊: group_id
    type: 'private' | 'group';
  };
  content: string;              // 消息内容
  raw: OneBotMessage;           // 原始消息对象
  timestamp: number;            // 时间戳
}
```

### 3.3 触发机制

| 场景 | 触发条件 |
|------|----------|
| 群聊 | @机器人 + 关键词前缀（如 `/`） |
| 私聊 | 所有消息 |

```yaml
channels:
  qq:
    enabled: true
    trigger:
      group:
        at: true              # 必须 @ 机器人
        keyword: ["/"]        # 或以斜杠开头
      private:
        enabled: true         # 私聊全部接收
```

### 3.4 消息处理流程

```mermaid
sequenceDiagram
    participant Q as QQ客户端
    participant N as NapCat
    participant G as Gateway
    participant R as Runner

    Q->>N: 发送消息
    N->>G: WebSocket 推送
    G->>G: 验证格式
    G->>G: 触发检查
    alt 需要响应
        G->>R: RPC: sendMessage
        R->>R: Agent 循环
        R->>G: 返回响应
        G->>N: 调用 API 发送
        N->>Q: 收到消息
    else 无需响应
        G-->>N: 忽略
    end
```

---

## 4. Agent Runner 设计

### 4.1 Agent 循环

```python
async def run_agent(message: UnifiedMessage) -> str:
    # 1. 加载上下文
    context = await memory.load_context(message.chat.id)
    
    # 2. 组装 prompt
    prompt = prompt_builder.build(message, context)
    
    # 3. LLM 循环
    for step in range(max_steps):
        response = await llm.chat(prompt)
        
        if response.tool_calls:
            # 执行工具
            for tool_call in response.tool_calls:
                result = await tools.execute(tool_call)
                prompt += f"\n\n结果: {result}"
        else:
            # 直接回复
            return response.content
    
    return "已达到最大调用次数"
```

### 4.2 核心参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `max_steps` | 10 | 最大工具调用轮次 |
| `timeout` | 120s | LLM 调用超时 |
| `tools_timeout` | 30s | 工具执行超时 |
| `temperature` | 0.7 | LLM 温度参数 |

### 4.3 工具系统

| 工具 | 功能 | 安全等级 |
|------|------|----------|
| `Read` | 读取文件内容 | 低 |
| `Write` | 写入/创建文件 | 中 |
| `Bash` | 执行 shell 命令 | 高 |
| `Browser` | 浏览器自动化 | 中 |

### 4.4 安全边界

| 机制 | 实现 |
|------|------|
| **白名单** | 配置文件指定允许的 bash 命令 |
| **路径限制** | 文件操作限制在 `~/.clawchat/workspace/*` |
| **命令拦截** | 正则匹配危险命令（rm -rf、sudo 等） |
| **执行超时** | 默认 30s，超时自动终止 |
| **输出截断** | 工具输出超过阈值自动截断 |

```yaml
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
    allowed_paths:
      - "${workspace}/*"
    max_file_size: 10485760  # 10MB
  tools_timeout: 30000       # 30s
```

---

## 5. 记忆系统设计

### 5.1 存储结构

```
~/.clawchat/
├── workspace/              # 文件操作工作目录
├── memories/
│   ├── 2026-02-14.md      # 每日记忆
│   ├── 2026-02-13.md
│   └── MEMORY.md          # 精选长期记忆
├── conversations/
│   ├── {chat_id}.jsonl    # 会话转录
└── config.yaml            # 配置文件
```

### 5.2 记忆文件格式

```markdown
<!-- memories/2026-02-14.md -->
# 2026-02-14

## 用户偏好
- 喜欢简洁的技术文档

## 项目状态
- ClawChat: 开发中

## 待办
- [ ] 完成 Gateway 骨架
```

### 5.3 上下文加载

```python
async def load_context(chat_id: str) -> List[str]:
    # 1. 加载今日记忆
    today = await read_memory(f"memories/{today}.md")
    
    # 2. 加载昨日记忆
    yesterday = await read_memory(f"memories/{yesterday}.md")
    
    # 3. 加载会话历史 (最近 N 条)
    history = await load_history(chat_id, limit=10)
    
    return [today, yesterday, history]
```

---

## 6. 接口设计

### 6.1 Gateway → Runner RPC

```json
// 请求: sendMessage
{"jsonrpc": "2.0", "method": "sendMessage", "params": {...}, "id": "1"}

// 响应: stream 模式
{"jsonrpc": "2.0", "method": "message", "params": {"content": "..."}}
{"jsonrpc": "2.0", "method": "done", "params": {"final": true}, "id": "1"}
```

### 6.2 HTTP API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/api/message` | POST | 发送消息 |
| `/api/session/:id/history` | GET | 获取历史 |
| `/api/config` | GET/POST | 配置管理 |

---

## 7. 模块结构

```
clawchat/
├── gateway/                    # Gateway 网关 (Node.js)
│   ├── src/
│   │   ├── channels/
│   │   │   └── qq/            # QQ 适配器
│   │   ├── core/
│   │   │   ├── router.ts      # 消息路由
│   │   │   ├── session.ts    # 会话管理
│   │   │   └── rpc.ts        # RPC 客户端
│   │   ├── server/
│   │   │   ├── ws.ts          # WebSocket 服务器
│   │   │   └── http.ts        # HTTP API
│   │   └── index.ts
│   └── package.json
│
├── runner/                     # Agent Runner (Python)
│   ├── src/
│   │   ├── agent/
│   │   │   ├── runner.py      # Agent 主循环
│   │   │   ├── prompt.py      # Prompt 模板
│   │   │   └── tools.py       # 工具管理
│   │   ├── memory/
│   │   │   ├── store.py       # 记忆存储
│   │   │   └── retrieval.py   # 检索
│   │   ├── llm/
│   │   │   └── client.py      # LLM 客户端
│   │   └── tools/             # 内置工具
│   │       ├── file.py
│   │       ├── bash.py
│   │       └── browser.py
│   └── pyproject.toml
│
├── cli/                        # CLI 工具
│
└── config.yaml                 # 配置文件
```

---

## 8. MVP 里程碑

| 阶段 | 任务 | 周期 |
|------|------|------|
| **Phase 1** | 基础框架搭建 (Gateway + Runner 骨架) | 1 周 |
| **Phase 2** | QQ 接入 (NapCat 集成、消息收发) | 1 周 |
| **Phase 3** | LLM 调用 (单一模型、基础对话) | 1 周 |
| **Phase 4** | 工具系统 (文件、Bash) | 1 周 |
| **Phase 5** | 记忆系统 (上下文加载) | 1 周 |
| **Phase 6** | 集成测试 + MVP 发布 | 1 周 |

---

## 9. 后续扩展

| 功能 | 说明 |
|------|------|
| 多模型轮换 | Key 池管理、多模型支持 |
| MCP 扩展 | 外部工具协议 |
| 向量检索 | Qdrant 集成 |
| Web UI | 管理后台 |
| Docker 部署 | 容器化 |

---

*文档版本: v1.0*
