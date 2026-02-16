# ClawChat 核心 AI 对话能力设计文档

## 文档信息

| 项目 | 内容 |
|------|------|
| 版本 | v1.0 |
| 创建日期 | 2026-02-16 |
| 作者 | ClawChat Team |
| 状态 | 已批准 |

---

## 1. 概述

### 1.1 项目背景

ClawChat 是一个基于 QQ 机器人的 AI 助手项目，当前已实现基础的 LLM 对话、PC 远程控制和生活服务查询功能。为了提升系统的扩展性和智能化水平，需要对核心 AI 对话能力进行全面升级。

### 1.2 设计目标

1. **统一 LLM 接口**：提供单一的 LLM 客户端接口，支持多种 LLM 提供商
2. **工具调用能力**：实现完整的工具注册、发现和执行机制
3. **智能记忆系统**：支持对话历史、语义记忆和工作记忆三层架构
4. **可扩展 Skills**：支持基于 SKILL.md 的动态技能加载

### 1.3 技术选型

| 组件 | 技术选型 | 理由 |
|------|---------|------|
| LLM 接口 | 统一 Gateway 模式 | 简化调用，支持多提供商切换 |
| 向量数据库 | ChromaDB | 轻量级、纯 Python、无需外部服务 |
| Skill 格式 | SKILL.md (YAML + Markdown) | 参考 OpenClaw，易于编写和维护 |
| 异步框架 | asyncio | Python 原生支持，性能优秀 |

---

## 2. 系统架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           ClawChat Runner                                │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                      Agent Runner (协调层)                         │  │
│  │  • 消息路由与分发                                                   │  │
│  │  • 会话管理                                                        │  │
│  │  • 错误处理与重试                                                   │  │
│  └───────────────────────────────┬───────────────────────────────────┘  │
│                                  │                                       │
│  ┌───────────────────────────────┼───────────────────────────────────┐  │
│  │                      核心能力层                                      │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │  │
│  │  │ LLM Gateway │  │Tool Executor│  │Skill Manager│                │  │
│  │  │             │  │             │  │             │                │  │
│  │  │ • 统一接口   │  │ • 工具发现   │  │ • SKILL解析 │                │  │
│  │  │ • 工具调用   │  │ • 执行调度   │  │ • 动态加载   │                │  │
│  │  │ • 流式响应   │  │ • 结果处理   │  │ • 生命周期   │                │  │
│  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘                │  │
│  │         │                │                │                        │  │
│  │  ┌──────▼──────┐  ┌──────▼──────┐  ┌──────▼──────┐                │  │
│  │  │  Provider   │  │ Tool Registry│  │ Skill Loader│                │  │
│  │  │  Adapters   │  │             │  │             │                │  │
│  │  │             │  │ • 内置工具   │  │ • 文件扫描   │                │  │
│  │  │ • OpenAI    │  │ • 自定义工具 │  │ • 元数据缓存 │                │  │
│  │  │ • Claude    │  │ • 权限控制   │  │ • 热更新    │                │  │
│  │  │ • DeepSeek  │  │             │  │             │                │  │
│  │  │ • ...       │  │             │  │             │                │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘                │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                  │                                       │
│  ┌───────────────────────────────┼───────────────────────────────────┐  │
│  │                      记忆层 (Memory Layer)                          │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │  │
│  │  │ Conversation│  │  Semantic   │  │   Working   │                │  │
│  │  │   Memory    │  │   Memory    │  │   Memory    │                │  │
│  │  │             │  │             │  │             │                │  │
│  │  │ • 对话历史   │  │ • ChromaDB  │  │ • 上下文窗口 │                │  │
│  │  │ • 会话隔离   │  │ • 向量嵌入   │  │ • 重要信息   │                │  │
│  │  │ • JSONL存储  │  │ • 语义检索   │  │ • 用户偏好   │                │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘                │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 目录结构

```
runner/src/
├── agent/
│   ├── runner.py          # 主协调器（重构）
│   └── prompt.py          # 提示词构建
├── llm/
│   ├── __init__.py        # 导出 LLMGateway, create_gateway
│   ├── gateway.py         # LLM Gateway（统一客户端）
│   ├── types.py           # 类型定义
│   └── providers/
│       ├── __init__.py    # Provider 工厂
│       ├── base.py        # Provider 基类
│       ├── openai.py      # OpenAI 适配器
│       ├── anthropic.py   # Claude 适配器
│       ├── deepseek.py    # DeepSeek 适配器
│       ├── zhipu.py       # 智谱适配器
│       ├── kimi.py        # Kimi 适配器
│       ├── qwen.py        # 通义千问适配器
│       ├── google.py      # Gemini 适配器
│       └── openrouter.py  # OpenRouter 适配器
├── tools/
│   ├── __init__.py        # 导出 ToolExecutor, ToolRegistry
│   ├── executor.py        # 工具执行器
│   ├── registry.py        # 工具注册表
│   ├── base.py            # Tool 基类
│   ├── schema.py          # 工具 Schema 定义
│   ├── file.py            # 文件工具
│   ├── bash.py            # Bash 工具
│   ├── amap.py            # 高德地图工具
│   └── system.py          # 系统控制工具
├── skills/
│   ├── __init__.py        # 导出 SkillManager
│   ├── manager.py         # Skill 管理器
│   ├── loader.py          # Skill 加载器
│   ├── parser.py          # SKILL.md 解析器
│   ├── executor.py        # Skill 执行器
│   ├── base.py            # Skill 基类
│   ├── types.py           # 类型定义
│   └── builtin/           # 内置 Skills
│       ├── __init__.py
│       ├── translator.md  # 翻译助手
│       └── web_search.md  # 网页搜索
├── memory/
│   ├── __init__.py        # 导出 MemoryManager
│   ├── manager.py         # 记忆管理器
│   ├── types.py           # 类型定义
│   ├── conversation.py    # 对话记忆
│   ├── semantic.py        # 语义记忆
│   ├── working.py         # 工作记忆
│   └── embeddings.py      # 嵌入向量生成
└── core/
    ├── types.py           # 全局类型定义
    └── ...                # 现有核心模块
```

---

## 3. 多LLM支持模块

### 3.1 模块职责

提供统一的 LLM 调用接口，屏蔽不同提供商的 API 差异，支持工具调用和流式响应。

### 3.2 核心接口

```python
class LLMGateway:
    """LLM 统一网关"""
    
    def register_tool(tool: ToolDefinition) -> None
    def register_tools(tools: list[ToolDefinition]) -> None
    def get_tools() -> list[ToolDefinition]
    def clear_tools() -> None
    
    async def chat(messages, use_tools=True) -> LLMResponse
    async def chat_stream(messages, use_tools=True) -> AsyncIterator[LLMResponse]
    async def chat_with_tool_execution(messages, tool_executor, max_iterations=5) -> LLMResponse
```

### 3.3 Provider 接口

```python
class BaseProvider(ABC):
    """Provider 抽象基类"""
    
    PROVIDER_NAME: str
    SUPPORTS_TOOLS: bool
    SUPPORTS_STREAMING: bool
    
    async def chat(messages, tools=None) -> LLMResponse
    async def chat_stream(messages, tools=None) -> AsyncIterator[LLMResponse]
    def supports_tools() -> bool
    def supports_streaming() -> bool
```

### 3.4 支持的提供商

| 提供商 | 工具调用 | 流式响应 | 备注 |
|--------|---------|---------|------|
| OpenAI | ✅ | ✅ | GPT-4, GPT-3.5 |
| Anthropic | ✅ | ✅ | Claude 3 系列 |
| DeepSeek | ✅ | ✅ | DeepSeek Chat/Reasoner |
| 智谱 | ✅ | ✅ | GLM-4 系列 |
| Kimi | ✅ | ✅ | Moonshot |
| 通义千问 | ✅ | ✅ | Qwen 系列 |
| Google | ✅ | ✅ | Gemini |
| OpenRouter | ✅ | ✅ | 多模型聚合 |

### 3.5 数据流

```
用户消息
    │
    ▼
┌─────────────┐
│ LLM Gateway │
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────┐
│          Provider Adapter            │
│  1. normalize_messages()             │
│  2. normalize_tools()                │
│  3. API 调用                         │
│  4. parse_response()                 │
└─────────────────────────────────────┘
       │
       ▼
┌─────────────┐
│ LLMResponse │
│ • content   │
│ • tool_calls│
│ • usage     │
└─────────────┘
```

---

## 4. 工具调用模块

### 4.1 模块职责

管理工具的注册、发现和执行，提供安全的工具调用机制。

### 4.2 核心接口

```python
class ToolRegistry:
    """工具注册表"""
    
    def register(tool: BaseTool) -> None
    def unregister(name: str) -> bool
    def get(name: str) -> Optional[BaseTool]
    def list_all() -> list[str]
    def get_schemas() -> list[ToolSchema]
    def get_tool_definitions() -> list[ToolDefinition]

class ToolExecutor:
    """工具执行器"""
    
    async def execute(tool_name, arguments, timeout=None) -> ToolResult
    async def execute_batch(calls) -> list[ToolResult]
    async def execute_tool_calls(tool_calls) -> dict[str, ToolResult]
```

### 4.3 Tool 接口

```python
class BaseTool(ABC):
    """工具抽象基类"""
    
    @property
    def schema() -> ToolSchema
    
    async def execute(**kwargs) -> ToolResult
    
    def validate_arguments(arguments) -> tuple[bool, Optional[str]]
```

### 4.4 内置工具

| 工具名称 | 类别 | 描述 | 危险等级 |
|---------|------|------|---------|
| file_read | FILE | 读取文件内容 | 低 |
| file_write | FILE | 写入文件内容 | 中 |
| file_list | FILE | 列出目录内容 | 低 |
| bash | SYSTEM | 执行 Bash 命令 | 高 |
| amap_search | NETWORK | 高德地图 POI 搜索 | 低 |
| system_status | SYSTEM | 获取系统状态 | 低 |

### 4.5 安全机制

1. **参数验证**：执行前验证参数类型和范围
2. **超时控制**：默认 30 秒超时，可配置
3. **并发限制**：最多 5 个并发工具执行
4. **危险标记**：危险工具需要额外确认

---

## 5. 上下文记忆模块

### 5.1 模块职责

管理对话历史、语义记忆和工作记忆，提供智能的上下文构建能力。

### 5.2 三层记忆架构

```
┌─────────────────────────────────────────────────────────────┐
│                     Memory Manager                           │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ Conversation│  │  Semantic   │  │   Working   │         │
│  │   Memory    │  │   Memory    │  │   Memory    │         │
│  │             │  │             │  │             │         │
│  │ 对话历史     │  │ 长期记忆     │  │ 临时状态     │         │
│  │ JSONL存储    │  │ ChromaDB    │  │ 内存存储     │         │
│  │ 会话隔离     │  │ 向量检索     │  │ TTL过期      │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 5.3 核心接口

```python
class MemoryManager:
    """记忆管理器"""
    
    async def get_context(chat_id, query=None) -> MemoryContext
    async def save_message(chat_id, role, content) -> None
    async def save_memory(content, metadata=None) -> Memory
    async def search_memories(query, limit=5) -> list[Memory]
    
    def set_working_memory(key, value, ttl=None) -> None
    def get_working_memory(key) -> Optional[Any]
    def set_preference(user_id, key, value) -> None
    def get_preference(user_id, key) -> Any
```

### 5.4 记忆类型

| 类型 | 存储 | 用途 | 持久性 |
|------|------|------|--------|
| Conversation | JSONL 文件 | 对话历史 | 持久化 |
| Semantic | ChromaDB | 长期记忆 | 持久化 |
| Working | 内存 | 临时状态 | 会话级 |

### 5.5 语义记忆流程

```
重要信息 → 嵌入向量化 → 存入 ChromaDB
                              │
用户查询 → 向量化 → 相似度搜索 ←┘
                              │
                              ▼
                        相关记忆返回
```

---

## 6. Skills 系统

### 6.1 模块职责

支持基于 SKILL.md 文件的动态技能加载，提供触发器匹配和执行调度。

### 6.2 SKILL.md 格式

```yaml
---
name: skill_name
version: 1.0.0
description: Skill description
triggers:
  - type: command
    pattern: /skill
  - type: keyword
    pattern: 关键词
tools:
  - file
  - bash
priority: normal
---

# Instructions

具体的指令内容...

## 示例

用户输入示例...
```

### 6.3 核心接口

```python
class SkillManager:
    """Skill 管理器"""
    
    def load_skills(paths) -> int
    def load_skill(path) -> Optional[Skill]
    def unload_skill(name) -> bool
    def reload_skill(name) -> Optional[Skill]
    
    def get_skill(name) -> Optional[Skill]
    def get_all_skills() -> list[Skill]
    def match_skill(text) -> Optional[Skill]
    
    async def execute_skill(name, context) -> SkillResult
    async def execute_matching_skill(text, context) -> tuple[Skill, SkillResult]
```

### 6.4 触发器类型

| 类型 | 匹配规则 | 示例 |
|------|---------|------|
| command | 消息以指定前缀开头 | `/翻译` |
| keyword | 消息包含指定关键词 | `翻译` |
| intent | 正则表达式匹配 | `翻译.*到.*` |
| manual | 仅手动调用 | - |

### 6.5 优先级调度

Skills 按优先级排序，高优先级优先匹配：

1. CRITICAL (100): 系统关键技能
2. HIGH (10): 重要技能
3. NORMAL (5): 普通技能（默认）
4. LOW (1): 低优先级技能

---

## 7. 集成设计

### 7.1 Agent Runner 重构

```python
class AgentRunner:
    def __init__(self, config: dict):
        self.llm = create_gateway(
            provider=config["llm"]["provider"],
            model=config["llm"]["model"],
            api_key=config["llm"]["api_key"]
        )
        
        self.tool_registry = create_default_registry(config)
        self.tool_executor = ToolExecutor(self.tool_registry)
        
        self.memory = create_memory_manager(
            data_dir=config["memory"]["data_dir"],
            openai_api_key=config["llm"]["api_key"]
        )
        
        self.skills = create_skill_manager(
            llm_gateway=self.llm,
            tool_executor=self.tool_executor,
            skill_paths=config.get("skill_paths", [])
        )
        
        self.llm.register_tools(self.tool_registry.get_tool_definitions())
    
    async def run(self, message: str, chat_id: str) -> str:
        skill, result = await self.skills.execute_matching_skill(
            message, self._build_context(chat_id, message)
        )
        
        if skill:
            return result.response
        
        context = await self.memory.get_context(chat_id, message)
        messages = build_prompt(message, context)
        
        response = await self.llm.chat_with_tool_execution(
            messages=messages,
            tool_executor=self._tool_executor
        )
        
        await self.memory.save_message(chat_id, "user", message)
        await self.memory.save_message(chat_id, "assistant", response.content)
        
        return response.content
```

### 7.2 配置文件更新

```yaml
llm:
  provider: deepseek
  model: deepseek-chat
  api_key: ${DEEPSEEK_API_KEY}

memory:
  data_dir: ~/.clawchat
  embedding_model: text-embedding-3-small

skills:
  paths:
    - ~/.clawchat/skills
    - ./skills
  auto_reload: true
  reload_interval: 60

tools:
  bash:
    allowed: [git, npm, node, python, pip]
    forbidden: [rm -rf /, sudo]
    timeout: 30000
  file:
    workspace: ~/.clawchat/workspace
```

---

## 8. 测试策略

### 8.1 单元测试

| 模块 | 测试重点 |
|------|---------|
| LLM Gateway | Provider 切换、工具调用、流式响应 |
| Tool Executor | 参数验证、超时控制、并发执行 |
| Memory Manager | 记忆存储、语义搜索、过期清理 |
| Skill Manager | 解析正确性、触发匹配、热更新 |

### 8.2 集成测试

1. 端到端对话流程
2. 工具调用链
3. 记忆持久化
4. Skill 触发与执行

### 8.3 性能测试

1. 并发请求处理
2. 向量搜索延迟
3. 内存使用监控

---

## 9. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| ChromaDB 依赖 | 增加部署复杂度 | 提供纯文件存储备选方案 |
| API 调用失败 | 功能不可用 | 实现重试机制和降级策略 |
| 工具执行超时 | 用户体验差 | 设置合理超时，异步通知 |
| 内存泄漏 | 长期运行不稳定 | 定期清理、资源监控 |

---

## 10. 附录

### A. 依赖列表

```
# requirements.txt 新增依赖
chromadb>=0.4.0
pyyaml>=6.0
```

### B. 迁移指南

1. 删除 `llm/client.py`
2. 删除 `memory/store.py`
3. 更新 `agent/runner.py` 使用新接口
4. 更新配置文件格式

### C. 参考资料

- OpenClaw 官方文档: https://docs.openclaw.ai
- ChromaDB 文档: https://docs.trychroma.com
- OpenAI API 文档: https://platform.openai.com/docs

---

*文档结束*
