# ClawChat 项目开发规划

> 基于 OpenClaw 架构的多渠道 AI Agent 基础设施

## 1. 技术栈选型

### 1.1 核心语言与运行时

| 组件 | 推荐技术 | 理由 |
|------|----------|------|
| **Gateway 网关** | Node.js (TypeScript) | 高并发 WebSocket 处理，生态丰富 |
| **Agent Runner** | Python | LLM/ML 生态最强，工具调用成熟 |
| **插件系统** | TypeScript | 与 Gateway 一致，便于扩展 |
| **CLI 工具** | TypeScript (Oclif) | 构建命令行工具成熟方案 |

### 1.2 基础设施

| 组件 | 推荐技术 | 理由 |
|------|----------|------|
| **消息存储** | SQLite + FTS5 | 向量+关键词混合检索，轻量级 |
| **向量存储** | Qdrant / Milvus | 生产级向量数据库 |
| **消息队列** | Redis (Pub/Sub) | 跨进程通信，实时性好 |
| **缓存** | Redis | 会话状态、限流 |
| **日志** | Pino (Node) / Loguru (Python) | 结构化日志 |

### 1.3 AI 集成

| 组件 | 推荐技术 | 理由 |
|------|----------|------|
| **LLM SDK** | LangChain / LangGraph | 工具调用、记忆管理标准化 |
| **模型支持** | OpenAI / Anthropic / 国产模型 (GLM/Qwen) | 灵活切换 |
| **浏览器控制** | Playwright / Puppeteer | 网页自动化 |

---

## 2. 系统架构设计

### 2.1 整体架构图

```mermaid
flowchart TB
    subgraph Channels["渠道接入层"]
        direction TB
        WX["微信插件"]
        QQ["QQ 插件"]
        TG["Telegram"]
        DC["Discord"]
    end

    subgraph Gateway["Gateway 网关"]
        WS["WebSocket<br/>:18789"]
        HTTP["HTTP API<br/>:18793"]
    end

    subgraph Engine["Agent 引擎层"]
        AR["Agent Runner<br/>- Prompt 组装<br/>- 历史加载<br/>- 工具循环"]
        
        subgraph Tools["工具系统"]
            FILE["文件读写"]
            BASH["代码执行"]
            BRO["浏览器控制"]
            MCP["MCP 工具"]
        end
        
        subgraph Memory["记忆系统"]
            JSONL["JSONL 转录"]
            MD["Markdown 记忆"]
            RET["向量+关键词检索"]
        end
    end

    subgraph Control["控制平面"]
        WEB["Web UI<br/>(可选)"]
        CLI["CLI 工具"]
        CFG["配置管理"]
    end

    Channels --> Gateway
    Gateway --> WS
    Gateway --> HTTP
    WS --> AR
    AR --> Tools
    AR --> Memory
    AR --> Control
```

### 2.2 核心组件设计

#### Gateway 网关 (Node.js)

```
职责：
- 维护所有消息渠道连接
- 消息协议适配与路由
- 会话与上下文管理
- RPC 调度至 Agent Runner
- 响应回传

端口：
- WebSocket: 18789 (loopback only)
- HTTP: 18793
```

#### Agent Runner (Python)

```
职责：
- LLM 调用管理（多模型轮换、Key 冷却）
- Prompt 组装与历史管理
- 工具调用循环
- 执行结果处理

通信：
- 与 Gateway: gRPC / HTTP
- 工具执行: 子进程隔离
```

#### 记忆系统

```
存储结构：
- conversations/: JSONL 转录（可回放）
- memories/: Markdown 记忆文件（可编辑）
- vectors/: Qdrant 向量索引

检索：
- 混合检索：向量相似度 + 关键词 (FTS5)
- SQLite FTS5 做快速预筛
```

### 2.3 记忆系统详解

OpenClaw 的记忆系统采用**Markdown 文件 + 混合检索**方案，是最值得借鉴的核心组件。

#### 2.3.1 记忆分层架构

```mermaid
flowchart TB
    subgraph Session["会话层"]
        TODAY["memory/YYYY-MM-DD.md<br/>每日日志"]
        YEST["memory/YYYY-MM-DD.md<br/>昨日日志"]
    end
    
    subgraph LongTerm["长期记忆层"]
        MEM["MEMORY.md<br/>精选记忆"]
    end
    
    subgraph Storage["存储层"]
        JSONL["conversations/<id>.jsonl<br/>会话转录"]
        VEC["Qdrant 向量索引"]
    end
    
    Session --> |"读取今日+昨日"| LLM
    LongTerm --> |"仅主会话私聊"| LLM
    JSONL --> |"可回放历史"| LLM
    VEC --> |"语义检索"| LLM
```

#### 2.3.2 记忆文件格式

```markdown
<!-- memory/2026-02-14.md -->
# 2026-02-14

## 用户偏好
- 喜欢简洁的技术文档
- 使用 VS Code 作为主要编辑器

## 项目状态
- ClawChat: MVP 开发中
- 计划使用 Qdrant 向量存储

## 待办
- [ ] 完成 Gateway 骨架
- [ ] 调研 QQ 插件方案
```

#### 2.3.3 QMD 混合检索

| 检索方式 | 用途 | 优势 |
|----------|------|------|
| **BM25 关键词** | 快速精确匹配 | 速度快，无语义漂移 |
| **向量语义搜索** | 语义相关性 | 理解意图，容忍表述差异 |
| **混合评分融合** | 综合结果排序 | 平衡精确与语义 |

```python
# 检索流程伪代码
async def search_memory(query: str, session_id: str) -> List[MemoryItem]:
    # 1. BM25 关键词检索
    bm25_results = await bm25_search(query, index="memory_fts5")
    
    # 2. 向量语义检索
    vector_results = await qdrant.search(
        query, 
        filter={"session_id": session_id}
    )
    
    # 3. 评分融合 (RRF - Reciprocal Rank Fusion)
    fused = rrf_fusion(bm25_results, vector_results, k=60)
    
    # 4. 返回 Top-K 结果
    return await fetch_details(fused[:10])
```

### 2.4 工具系统详解

工具系统是 Agent 的"手"，也是安全风险的主要来源。参考 OpenClaw 的设计。

#### 2.4.1 工具调用架构

```mermaid
flowchart LR
    LLM["LLM<br/>Tool Call"] --> TD["Tool Definition<br/>Schema"]
    TD --> TT["Tool Type<br/>类型路由"]
    TT --> |"Bash"| SB["Sandbox<br/>沙箱执行"]
    TT --> |"File"| FF["File System<br/>路径限制"]
    TT --> |"Browser"| BP["Browser Pool<br/>浏览器池"]
    TT --> |"MCP"| MP["MCP Client<br/>外部服务"]
    SB --> RO["Result<br/>结果处理"]
    FF --> RO
    BP --> RO
    MP --> RO
```

#### 2.4.2 安全边界设计

OpenClaw 的安全核心是 **allowlist + 结构化拦截**：

| 安全机制 | 说明 | 实现 |
|----------|------|------|
| **Allowlist 白名单** | 仅允许预定义命令/路径 | 配置文件 |
| **路径限制** | 限制文件操作范围 | `workspace/*` |
| **命令替换** | 危险命令自动替换 | 正则匹配 |
| **子 Shell 隔离** | 独立进程执行 | Docker/nsjail |
| **执行超时** | 防止无限等待 | 30s 默认 |

```typescript
// 工具权限配置示例
interface ToolPolicy {
  bash: {
    allowedCommands: string[];  // ["git", "npm", "python", ...]
    forbiddenPatterns: RegExp[]; // [/\brm -rf\b/, /\bsudo\b/]
    timeout: number; // ms
    sandbox: boolean;
  };
  file: {
    allowedPaths: string[]; // ["${workspace}/*"]
    forbiddenPatterns: RegExp[];
    maxFileSize: number;
  };
  browser: {
    headless: boolean;
    userDataDir: string;
  };
}
```

#### 2.4.3 内置工具清单

| 工具 | 功能 | 风险等级 |
|------|------|----------|
| **Read** | 读取文件内容 | 低 |
| **Write** | 写入/创建文件 | 中 |
| **Bash** | 执行 shell 命令 | 高 |
| **Browser** | 浏览器自动化 | 中 |
| **Grep** | 代码搜索 | 低 |
| **Glob** | 文件查找 | 低 |
| **MCP** | 外部工具扩展 | 中 |

#### 2.4.4 MCP 工具支持

MCP (Model Context Protocol) 是标准化工具扩展协议：

```mermaid
flowchart TB
    MCP["MCP Server<br/>(外部服务)"] -->|"SSE"| MCPC["MCP Client<br/>ClawChat"]
    MCPC -->|"Tool Schema"| TOOL["Tool Registry"]
    TOOL --> LLM
    LLM -->|"Tool Call"| TOOL
    TOOL -->|"Execute"| MCPC
    MCPC -->|"Result"| LLM
```

**支持的 MCP 服务：**
- 文件系统服务
- GitHub/GitLab 服务
- 数据库服务
- Puppeteer 浏览器服务
- 自定义业务服务

### 2.5 Agent 执行循环

Agent Runner 是整个系统的核心引擎，负责驱动 LLM 与工具的循环交互。

#### 2.5.1 执行流程

```mermaid
sequenceDiagram
    participant U as 用户消息
    participant G as Gateway
    participant R as Runner
    participant M as Memory
    participant L as LLM
    participant T as Tools

    U->>G: 消息入口
    G->>R: RPC 转发
    R->>M: 加载会话上下文
    R->>R: 组装 Prompt
    
    loop Agent Loop (Max 100轮)
        R->>L: 发送消息
        L-->>R: Tool Call / Response
        
        alt 需要工具
            R->>T: 执行工具
            T-->>R: 工具结果
            R->>M: 记录到上下文
        else 直接回复
            R->>G: 返回消息
        end
    end
    
    R->>M: 保存到记忆
    G-->>U: 推送响应
```

#### 2.5.2 核心参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `maxSteps` | 100 | 最大工具调用轮次 |
| `timeout` | 120s | 单次 LLM 调用超时 |
| `toolsTimeout` | 30s | 工具执行超时 |
| `temperature` | 0.7 | LLM 温度参数 |
| `model` | configurable | 切换模型 |

#### 2.5.3 Key 轮换策略

```python
class KeyPool:
    def __init__(self, keys: List[APIKey]):
        self.keys = keys
        self.cooldown = {}  # 速率限制冷却
    
    async def get_key(self, model: str) -> APIKey:
        # 1. 过滤可用 Key
        available = [k for k in self.keys 
                    if k.model == model 
                    and k not in self.cooldown]
        
        # 2. 轮询策略 (Round-Robin)
        key = available[len(self.call_count) % len(available)]
        
        # 3. 记录调用
        self.call_count += 1
        return key
    
    def on_rate_limit(self, key: APIKey):
        # 触发限流时冷却 60s
        self.cooldown[key] = time.time() + 60
```

---

## 3. 核心模块划分

### 3.1 模块结构

```
clawchat/
├── gateway/                    # Gateway 网关 (Node.js)
│   ├── src/
│   │   ├── channels/          # 渠道插件
│   │   │   ├── wechat/        # 微信
│   │   │   ├── qq/           # QQ (OneBot v11)
│   │   │   └── telegram/      # Telegram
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
│   │   │   ├── prompt.py     # Prompt 模板
│   │   │   └── tools.py      # 工具管理
│   │   ├── memory/
│   │   │   ├── store.py      # 记忆存储
│   │   │   ├── retrieval.py  # 混合检索
│   │   │   └── transcript.py # 转录
│   │   ├── llm/
│   │   │   ├── client.py     # LLM 客户端
│   │   │   └── pool.py       # Key 池管理
│   │   └── tools/            # 内置工具
│   │       ├── file.py
│   │       ├── bash.py
│   │       ├── browser.py
│   │       └── mcp.py
│   └── pyproject.toml
│
├── cli/                        # CLI 工具
│   └── src/
│
└── docs/                      # 文档
```

### 3.2 各模块详细说明

#### Gateway 模块 (gateway/)

| 目录/文件 | 说明 |
|-----------|------|
| `channels/` | 渠道插件目录 |
| `channels/wechat/` | 企业微信/个人微信适配器 |
| `channels/qq/` | QQ (OneBot v11) 适配器 |
| `channels/telegram/` | Telegram 适配器 |
| `core/router.ts` | 消息路由核心逻辑 |
| `core/session.ts` | 会话状态管理 |
| `core/rpc.ts` | Runner RPC 客户端 |
| `server/ws.ts` | WebSocket 服务器 |
| `server/http.ts` | HTTP REST API |
| `index.ts` | 入口文件 |

#### Runner 模块 (runner/)

| 目录/文件 | 说明 |
|-----------|------|
| `agent/runner.py` | Agent 主循环 |
| `agent/prompt.py` | Prompt 模板管理 |
| `agent/tools.py` | 工具注册与调度 |
| `memory/store.py` | 记忆存储层 |
| `memory/retrieval.py` | 混合检索 (BM25 + Vector) |
| `memory/transcript.py` | 会话转录 |
| `llm/client.py` | LLM API 客户端 |
| `llm/pool.py` | Key 池与轮换 |
| `tools/file.py` | 文件读写工具 |
| `tools/bash.py` | Shell 命令工具 |
| `tools/browser.py` | 浏览器控制工具 |
| `tools/mcp.py` | MCP 客户端 |

#### 配置文件结构

```yaml
# config.yaml
gateway:
  host: "0.0.0.0"
  port: 18789
  channels:
    qq:
      enabled: true
      endpoint: "http://127.0.0.1:5700"
    wechat:
      enabled: true
      corp_id: "${CORP_ID}"
      agent_id: "${AGENT_ID}"

runner:
  max_steps: 100
  timeout: 120
  models:
    - provider: "openai"
      model: "gpt-4"
      keys:
        - "${OPENAI_KEY_1}"
        - "${OPENAI_KEY_2}"

memory:
  workspace: "~/.clawchat/workspace"
  vector_store: "qdrant"
  qdrant:
    host: "localhost"
    port: 6333

security:
  allowlist:
    bash: ["git", "npm", "python", "node"]
    file: ["${workspace}/*"]
  sandbox:
    enabled: true
    type: "docker"  # or "nsjail"
```

### 3.2 接口定义

#### Gateway ↔ Runner RPC

```protobuf
service AgentService {
  // 发送消息给 Agent
  rpc SendMessage (MessageRequest) returns (stream MessageResponse);
  
  // 获取会话历史
  rpc GetHistory (HistoryRequest) returns (HistoryResponse);
  
  // 工具调用
  rpc ExecuteTool (ToolRequest) returns (ToolResponse);
}
```

---

## 4. 开发阶段规划

### 4.1 MVP 阶段（4-6 周）

| 周次 | 任务 | 交付物 |
|------|------|--------|
| **第1周** | 基础框架搭建 | Gateway 骨架、Runner 骨架、基础通信 |
| **第2周** | QQ 插件开发 | OneBot v11 适配、消息收发 |
| **第3周** | 微信插件开发 | 微信机器人适配（Webhook 方式） |
| **第4周** | Agent Runner 核心 | LLM 调用、基础工具（文件、bash） |
| **第5周** | 记忆系统 | JSONL 转录、简单检索 |
| **第6周** | 集成测试 | 端到端测试、MVP 发布 |

**MVP 最小功能：**
- [x] QQ 消息收发
- [x] 微信消息收发（企业微信/个人微信 Hook）
- [x] 基础 AI 对话
- [x] 简单记忆（会话上下文）

#### MVP 详细任务分解

```mermaid
gantt
    title MVP 开发里程碑
    dateFormat  YYYY-MM-DD
    section 第1周
    Gateway 骨架        :a1, 2026-02-16, 5d
    Runner 骨架         :a2, after a1, 2d
    section 第2周
    QQ 插件开发         :b1, 2026-02-23, 5d
    section 第3周
    微信插件开发        :c1, 2026-03-02, 5d
    section 第4周
    LLM 调用            :d1, 2026-03-09, 4d
    基础工具            :d2, after d1, 3d
    section 第5周
    记忆系统            :e1, 2026-03-16, 5d
    section 第6周
    集成测试            :f1, 2026-03-23, 5d
```

### 4.2 完整版阶段（8-12 周）

| 阶段 | 任务 | 周期 |
|------|------|------|
| **Phase 1** | 工具系统：浏览器控制、代码执行、MCP | 3周 |
| **Phase 2** | 记忆系统：向量检索、混合搜索 | 2周 |
| **Phase 3** | 安全系统：权限控制、审计日志 | 2周 |
| **Phase 4** | Web UI、CLI 完善 | 2周 |
| **Phase 5** | 性能优化、生产部署 | 3周 |

---

## 5. 微信 QQ 接入方案

### 5.1 QQ 接入（推荐方案）

**技术方案：OneBot v11 协议 + NapCat**

```mermaid
flowchart LR
    QQ["QQ客户端"] --> NAP[NapCat<br/>OneBot] --> GW[ClawChat<br/>Gateway]
```

**实现方式：**
- 使用 NapCat 作为 QQ 机器人框架（推荐）
- 或使用 go-cqhttp 作为兼容实现
- 协议：OneBot v11 (HTTP/WebSocket)
- 消息类型：C2C私聊、群聊、频道

**核心代码结构：**
```typescript
// channels/qq/src/index.ts
export class QQChannel implements ChannelAdapter {
  async connect(config: QQConfig): Promise<void>;
  async sendMessage(target: Target, message: Message): Promise<void>;
  onMessage(handler: MessageHandler): void;
}
```

### 5.2 微信接入

**技术方案（多选一）：**

| 方案 | 适用场景 | 复杂度 | 稳定性 |
|------|----------|--------|--------|
| **企业微信** | 企业用户 | 低 | 高 |
| **微信 Hook (WeChatHook)** | 个人微信 | 中 | 中 |
| **iPad 协议** | 个人微信 | 高 | 低 |

**推荐：企业微信 Webhook**

```mermaid
flowchart LR
    WX["企业微信<br/>应用"] --> WH[Webhook<br/>回调] --> GW[ClawChat<br/>Gateway]
```

**企业微信配置：**
1. 创建企业微信应用
2. 配置接收消息服务器（URL 指向 Gateway）
3. 获取 CorpID、Secret、AgentID
4. 配置可信 IP（Gateway 部署服务器 IP）

**发送消息：**
- 调用企业微信 API 发送应用消息
- 支持文本、图片、图文、模板消息

### 5.3 消息统一化处理

#### 5.3.1 消息处理流水线

```mermaid
flowchart TB
    subgraph Input["输入"]
        QQ["QQ 消息"]
        WX["微信消息"]
        TG["Telegram"]
    end

    subgraph Adapter["适配层"]
        PQ["QQ 适配器"]
        PW["WeChat 适配器"]
        PT["TG 适配器"]
    end

    subgraph Normalize["标准化"]
        NF["统一消息格式"]
    end

    subgraph Route["路由层"]
        GR["群组路由"]
        PR["私聊路由"]
        CR["频道路由"]
    end

    subgraph Process["处理层"]
        QM["消息队列"]
        AG["Agent Runner"]
    end

    Input --> Adapter
    PQ --> NF
    PW --> NF
    PT --> NF
    NF --> Route
    GR --> QM
    PR --> QM
    CR --> QM
    QM --> AG
```

#### 5.3.2 统一消息格式

```typescript
// 统一消息格式
interface UnifiedMessage {
  id: string;
  platform: 'qq' | 'wechat' | 'telegram';
  type: 'text' | 'image' | 'file' | 'voice';
  sender: {
    id: string;
    name: string;
    type: 'user' | 'group' | 'channel';
  };
  chat: {
    id: string;
    type: 'private' | 'group' | 'channel';
  };
  content: string;
  timestamp: number;
  raw: unknown; // 原始消息对象
}
```

---

## 6. 关键技术决策

### 6.1 为什么 Gateway 用 Node.js？

| 因素 | 理由 |
|------|------|
| **WebSocket** | Node.js 原生支持，高性能 |
| **渠道生态** | QQ/微信/Telegram SDK 最丰富 |
| **JSON 处理** | 消息协议处理方便 |
| **异步 I/O** | 高并发连接处理 |

### 6.2 为什么 Runner 用 Python？

| 因素 | 理由 |
|------|------|
| **LLM 生态** | LangChain、LlamaIndex 都是 Python |
| **工具生态** | Playwright、Subprocess、Puppeteer |
| **数据处理** | Pandas、NumPy 用于记忆处理 |
| **向量库** | Qdrant、Milvus Python SDK 更完善 |

### 6.3 进程模型

```mermaid
flowchart TB
    subgraph GW["Gateway Node.js"]
        direction LR
        QQ["QQ Plugin"]
        WX["WeChat Plugin"]
        TG["Telegram"]
        subgraph WS["WS Server :18789"]
            R["Router"]
            S["Session"]
            C["RPC Client"]
        end
        QQ --> R
        WX --> R
        TG --> R
        R --> S
        S --> C
    end
    C --> RNR
    RNR --> C
```

**数据流说明：**
1. 消息从各渠道插件进入 Gateway
2. 经过消息路由、会话管理处理
3. 通过 RPC 发送到 Runner
4. Runner 处理后执行工具并返回结果

### 6.4 安全审计与监控

#### 6.4.1 安全审计命令

```bash
# 基础审计
clawchat security audit

# 深度审计
clawchat security audit --deep

# 自动修复
clawchat security audit --fix
```

#### 6.4.2 审计检查项

| 检查项 | 说明 | 修复方式 |
|--------|------|----------|
| Gateway 认证暴露 | 检查是否暴露公网 | 添加认证 |
| 浏览器控制暴露 | 检查无密码访问 | 添加认证 |
| 权限过宽 | `groupPolicy="open"` | 改为 `allowlist` |
| 日志敏感信息 | `logging.redactSensitive="off"` | 改为 `tools` |
| 文件权限 | `~/.clawchat` 权限过宽 | 设为 `700` |

#### 6.4.3 日志与监控

```yaml
logging:
  level: "info"
  format: "json"
  redactSensitive: "tools"  # 仅对工具参数脱敏
  
metrics:
  enabled: true
  port: 9090
  endpoints:
    - "/metrics"
```

### 6.5 消息回调与 Webhook

#### 6.5.1 消息回调机制

```mermaid
flowchart LR
    Ext["外部系统"] -->|"POST /webhook"| GW[Gateway]
    GW -->|"消息转换"| MQ[消息队列]
    MQ -->|"分发"| R[Runner]
    R -->|"处理"| MQ
    MQ -->|"响应"| GW
    GW -->|"POST callback"| Ext
```

#### 6.5.2 Webhook 配置

```yaml
webhook:
  enabled: true
  path: "/webhook"
  secret: "${WEBHOOK_SECRET}"
  
  # 消息回调
  events:
    - "message.created"
    - "message.updated"
    - "tool.executed"
    - "agent.error"
  
  # 重试策略
  retry:
    maxAttempts: 3
    backoff: "exponential"
```

---

## 7. 下一步行动

### 立即执行

- [ ] 确认技术选型是否合理
- [ ] 确定优先接入的渠道（建议先做 QQ）
- [ ] 准备开发环境（Node.js + Python）
- [ ] 搭建基础项目结构

### 潜在风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 微信个人号封号 | 高 | 建议企业微信优先 |
| QQ 风控 | 中 | 限频、养号 |
| 模型成本 | 中 | Key 轮换、缓存 |

---

*文档版本: v1.1*
*创建时间: 2026-02-14*
*更新内容: 记忆系统详解、工具系统详解、Agent执行循环、模块详细说明、安全审计、Webhook配置*
