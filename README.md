# ClawChat

基于 OpenClaw 架构的多渠道 AI Agent 基础设施

## 功能特性

- QQ 群聊/私聊消息接入
- AI 对话能力（全功能工具调用）
- 安全可控的工具执行（文件读写、Bash 命令）
- 基础记忆系统
- WebSocket + JSON-RPC 通信

## 快速开始

### 1. 环境要求

- Node.js 18+
- Python 3.11+
- NapCat (QQ 机器人框架)

### 2. 安装依赖

```bash
# 安装 Gateway 依赖
cd gateway
npm install

# 安装 Runner 依赖
cd ../runner
pip install -e ".[dev]"
```

### 3. 配置环境变量

复制 `.env.example` 为 `.env` 并填写配置：

```bash
cp .env.example .env
```

### 4. 配置 QQ 机器人

1. 下载并配置 [NapCat](https://github.com/MrXiaoM/NapCat)
2. 启动 NapCat 并获取 WebSocket 地址（默认 `ws://127.0.0.1:5700`）
3. 修改 `config.yaml` 中的 `wsEndpoint`

### 5. 启动

```bash
# 终端 1: 启动 Gateway
cd gateway
npm run dev

# 终端 2: 启动 Runner
cd runner
python -m src.server.ws
```

### 6. 测试

在 QQ 中发送消息测试：
- 私聊：直接发送消息
- 群聊：@机器人 或以 `/` 开头

## 项目结构

```
clawchat/
├── gateway/           # Gateway 网关 (Node.js)
│   └── src/
│       ├── channels/ # 渠道适配器
│       ├── core/     # 核心模块
│       └── server/   # 服务器
├── runner/           # Agent Runner (Python)
│   └── src/
│       ├── agent/    # Agent 循环
│       ├── llm/      # LLM 客户端
│       ├── memory/   # 记忆系统
│       ├── tools/    # 工具系统
│       └── server/   # 服务器
├── config.yaml        # 配置文件
└── .env              # 环境变量
```

## 配置说明

### .env (必需)

复制 `.env.example` 为 `.env` 并填写配置：

```bash
cp .env.example .env
```

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `OPENAI_API_KEY` | OpenAI API Key | - |
| `ANTHROPIC_API_KEY` | Anthropic API Key | - |
| `LLM_PROVIDER` | LLM 提供商 (openai/anthropic) | openai |
| `LLM_MODEL` | 模型名称 | gpt-4 |

### config.yaml

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `gateway.port` | Gateway WebSocket 端口 | 18789 |
| `gateway.httpPort` | HTTP API 端口 | 18793 |
| `runner.port` | Runner 端口 | 18790 |
| `channels.qq.wsEndpoint` | NapCat WebSocket 地址 | ws://127.0.0.1:5700 |
| `channels.qq.trigger.group.at` | 群聊是否需要 @ | true |
| `channels.qq.trigger.group.keyword` | 触发关键词 | ["/"] |

## 安全配置

### config.yaml

```yaml
security:
  bash:
    allowed: [git, npm, node, python, pip]
    forbidden:
      - "rm -rf /"
      - "sudo"
  file:
    allowedPaths:
      - "~/.clawchat/workspace/*"
    maxFileSize: 10485760
  toolsTimeout: 30000
```

## 开发

```bash
# 类型检查
cd gateway && npx tsc --noEmit

# 代码格式化 (需要配置)
```

## 许可证

MIT
