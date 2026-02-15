# ClawChat

基于 OpenClaw 架构的多渠道 AI Agent 基础设施

## 功能特性

- QQ 群聊/私聊消息接入
- AI 对话能力（全功能工具调用）
- 安全可控的工具执行（文件读写，Bash 命令）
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

复制 `.env.example` 为 `.env` 并选择配置其中一个 LLM 提供商：

```bash
cp .env.example .env
```

### 4. 配置 LLM 提供商

在 `.env` 中选择配置 **一个** LLM 提供商：

#### OpenAI

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4
```

#### Anthropic (Claude)

```bash
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
LLM_MODEL=claude-3-opus
```

#### 智谱 AI (Zhipu)

```bash
LLM_PROVIDER=zhipu
ZHIPU_API_KEY=...
LLM_MODEL=glm-4
```

#### 千问 (Qwen)

```bash
LLM_PROVIDER=qwen
QWEN_API_KEY=sk-...
LLM_MODEL=qwen-turbo
```

#### Kimi (月之暗面)

```bash
LLM_PROVIDER=kimi
KIMI_API_KEY=...
LLM_MODEL=moonshot-v1-8k
```

#### DeepSeek

```bash
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-...
LLM_MODEL=deepseek-chat
```

#### 火山引擎 (Volcengine)

```bash
LLM_PROVIDER=volcengine
VOLCENGINE_API_KEY=...
VOLCENGINE_ENDPOINT=open.volcengineapi.com
LLM_MODEL=doubao-pro-32k
```

#### 魔搭 (ModelScope)

```bash
LLM_PROVIDER=modelscope
MODELSCOPE_API_KEY=...
LLM_MODEL=Qwen/Qwen2.5-7B-Instruct
```

#### OpenRouter (聚合多个模型)

```bash
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-...
LLM_MODEL=openai/gpt-4
```

#### Google (Gemini)

```bash
LLM_PROVIDER=google
GOOGLE_API_KEY=...
LLM_MODEL=gemini-pro
```

### 5. 配置 QQ 机器人

1. 下载并配置 [NapCat](https://github.com/NapNeko/NapCatQQ)
2. 启动 NapCat 并获取 WebSocket 地址（默认 `ws://127.0.0.1:5700`）
3. 修改 `config.yaml` 中的 `wsEndpoint`

### 6. 启动

```bash
# 终端 1: 启动 Gateway
cd gateway
npm run dev

# 终端 2: 启动 Runner
cd runner
python -m src.main
```

### 7. 配置 NapCat 反向 WebSocket

1. 访问 NapCat WebUI: `http://127.0.0.1:6099/webui?token=你的token`
2. 进入 **设置** → **OneBot** → **反向 WebSocket**
3. 添加新连接:
   - 名称: `ClawChat`
   - 地址: `ws://127.0.0.1:18789`
   - Token: (可留空)
4. 保存并重启 NapCat

### 8. 测试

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

| 变量               | 说明               | 适用范围   |
| ------------------ | ------------------ | ---------- |
| LLM_PROVIDER       | LLM 提供商         | 必填       |
| LLM_MODEL          | 模型名称           | 必填       |
| OPENAI_API_KEY     | OpenAI API Key     | openai     |
| ANTHROPIC_API_KEY  | Anthropic API Key  | anthropic  |
| ZHIPU_API_KEY      | 智谱 API Key       | zhipu      |
| QWEN_API_KEY       | 阿里云千问 API Key | qwen       |
| KIMI_API_KEY       | Kimi API Key       | kimi       |
| DEEPSEEK_API_KEY   | DeepSeek API Key   | deepseek   |
| VOLCENGINE_API_KEY | 火山引擎 API Key   | volcengine |
| MODELSCOPE_API_KEY | 魔搭 API Key       | modelscope |
| OPENROUTER_API_KEY | OpenRouter API Key | openrouter |
| GOOGLE_API_KEY     | Google API Key     | google     |

### config.yaml

| 配置项                            | 说明                   | 默认值              |
| --------------------------------- | ---------------------- | ------------------- |
| gateway.port                      | Gateway WebSocket 端口 | 18789               |
| gateway.httpPort                  | HTTP API 端口          | 18793               |
| runner.port                       | Runner 端口            | 18790               |
| channels.qq.wsEndpoint            | NapCat WebSocket 地址  | ws://127.0.0.1:5700 |
| channels.qq.trigger.group.at      | 群聊是否需要 @         | true                |
| channels.qq.trigger.group.keyword | 触发关键词             | ["/"]               |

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
```

## 许可证

MIT
