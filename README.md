# ClawChat 🤖

<p align="center">
  <img src="https://img.shields.io/badge/Node.js-18+-green?logo=nodedotjs" alt="Node.js 18+">
  <img src="https://img.shields.io/badge/Python-3.11+-blue?logo=python" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/License-MIT-yellow" alt="License: MIT">
  <img src="https://img.shields.io/badge/Platform-QQ%20Bot-red?logo=qq" alt="Platform: QQ Bot">
</p>

<p align="center">
  <strong>基于 OpenClaw 架构的多渠道 AI Agent 基础设施</strong><br>
  支持手机 QQ 远程控制 PC，集成高德地图生活服务，多 LLM 提供商支持
</p>

---

## ✨ 核心特性

### 🤖 AI 对话能力

- 支持多种 LLM 提供商（OpenAI、Claude、DeepSeek、Kimi、智谱等）
- 全功能工具调用（文件读写、Bash 命令、网络请求）
- 上下文记忆系统，支持多轮对话

### 📱 手机 QQ 远程控制 PC

通过手机 QQ 发送指令，即可远程控制电脑：

| 指令类别     | 可用指令           | 功能说明                     |
| ------------ | ------------------ | ---------------------------- |
| **系统控制** | `/锁屏`            | 锁定电脑屏幕                 |
|              | `/音量 50`         | 设置音量（0-100）            |
|              | `/静音`            | 切换静音状态                 |
| **文件管理** | `/文件列表 D:/`    | 查看目录文件列表             |
|              | `/创建文件夹 路径` | 创建新文件夹                 |
|              | `/下载 URL`        | 下载文件到电脑               |
| **信息查询** | `/系统状态`        | 查看 CPU、内存、磁盘使用情况 |
|              | `/电池状态`        | 查看电池电量和电源状态       |
|              | `/网络状态`        | 查看网络连接信息             |
|              | `/进程列表`        | 查看运行中的进程             |
|              | `/截图`            | 截取屏幕并保存到指定目录     |

### 🗺️ 高德地图生活服务

- `/设置位置 地址` - 设置当前位置
- `/上网` - 搜索附近网吧，含套餐信息
- `/吃饭` - 搜索附近餐厅，含评价和推荐理由
- `/娱乐` - 搜索附近娱乐场所（KTV、棋牌室、健身房等）
- `/洗脚` - 搜索附近洗浴按摩场所

### 🏗️ 技术架构

- **模块化设计**：支持多平台接入（QQ、企业微信、飞书预留接口）
- **服务注册机制**：动态注册和管理各类服务
- **指令解析引擎**：智能解析和执行用户指令
- **WebSocket + JSON-RPC**：实时双向通信

---

## 🚀 快速开始

### 环境要求

- **Node.js** 18+
- **Python** 3.11+
- **QQ 官方机器人**（需申请）

### 1. 克隆项目

```bash
git clone https://github.com/yourusername/clawchat.git
cd clawchat
```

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

复制 `.env.example` 为 `.env`：

```bash
cp .env.example .env
```

选择配置 **一个** LLM 提供商：

#### DeepSeek（推荐）

```bash
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-...
LLM_MODEL=deepseek-chat
```

#### OpenAI

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4
```

#### 其他提供商

支持 Anthropic、智谱 AI、千问、Kimi、火山引擎、魔搭、OpenRouter、Google 等，详见配置说明。

### 4. 配置 QQ 机器人

1. 在 [QQ 开放平台](https://q.qq.com/) 创建机器人
2. 获取 `AppID` 和 `AppSecret`
3. 编辑 `config.yaml`：

```yaml
channels:
  qq-official:
    enabled: true
    appId: "你的AppID"
    appSecret: "你的AppSecret"
    trigger:
      group:
        at: true
        keyword: ["/"]
      private:
        enabled: true
```

### 5. 配置高德地图（可选）

如需使用生活服务功能，需配置高德地图 API：

```yaml
services:
  amap:
    enabled: true
    apiKey: "你的高德地图API密钥"
```

获取方式：

1. 访问 [高德开放平台](https://lbs.amap.com/)
2. 注册账号并创建应用
3. 获取 Web服务 类型的 API Key

### 6. 配置截图保存路径（可选）

编辑 `runner/src/services/system_control.py`，修改默认截图目录：

```python
self._preferred_screenshot_dir = Path(r"E:\桌面\pic\ClawChat")  # Windows
# 或
self._preferred_screenshot_dir = Path("/Users/username/Pictures/ClawChat")  # macOS/Linux
```

### 7. 启动服务

```bash
# 终端 1: 启动 Gateway
cd gateway
npm run dev

# 终端 2: 启动 Runner
cd runner
python -m src.main
```

### 8. 测试

在 QQ 中发送消息测试：

- **私聊**：直接发送 `/系统状态`
- **群聊**：@机器人 或发送 `/系统状态`

---

## 📖 使用指南

### PC 远程控制指令

#### 系统控制

```
/锁屏                    # 锁定电脑屏幕
/音量 50                 # 设置音量为 50%
/静音                    # 切换静音状态
```

#### 文件管理

```
/文件列表 D:/            # 查看 D 盘根目录
/创建文件夹 E:/test      # 在 E 盘创建 test 文件夹
/下载 https://example.com/file.zip  # 下载文件
```

#### 信息查询

```
/系统状态                # 查看系统资源使用情况
/电池状态                # 查看电池信息
/网络状态                # 查看网络连接
/进程列表                # 查看运行进程
/截图                    # 截取屏幕保存到指定目录
```

### 生活服务指令

```
/设置位置 北京市海淀区    # 设置当前位置
/上网                    # 搜索附近网吧
/吃饭                    # 搜索附近餐厅
/娱乐                    # 搜索娱乐场所
/洗脚                    # 搜索洗浴按摩场所
```

---

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户接入层                                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ QQ官方机器人 │  │  企业微信    │  │        飞书             │  │
│  │  (已实现)    │  │  (预留接口)  │  │      (预留接口)          │  │
│  └──────┬──────┘  └──────┬──────┘  └───────────┬─────────────┘  │
└─────────┼────────────────┼─────────────────────┼────────────────┘
          │                │                     │
          └────────────────┴─────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Gateway 网关层                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ 协议适配器    │  │ 消息转换器    │  │   WebSocket/HTTP     │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└──────────────────────────────────┬──────────────────────────────┘
                                   │ JSON-RPC
                                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Runner 执行层                             │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                   指令解析引擎                             │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │  │
│  │  │指令注册表 │  │参数解析器 │  │权限验证器 │  │路由分发器 │  │  │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │  │
│  └───────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                   服务层                                   │  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐  │  │
│  │  │系统控制│ │文件管理│ │信息查询│ │高德地图│ │生活服务│  │  │
│  │  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘  │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📁 项目结构

```
clawchat/
├── 📁 gateway/                 # Gateway 网关 (Node.js + TypeScript)
│   └── src/
│       ├── channels/          # 渠道适配器 (QQ官方机器人)
│       ├── core/              # 核心模块 (RPC、路由)
│       └── server/            # WebSocket/HTTP 服务器
│
├── 📁 runner/                  # Agent Runner (Python)
│   └── src/
│       ├── agent/             # Agent 主循环和指令处理
│       ├── core/              # 核心模块 (服务注册、指令引擎)
│       ├── services/          # 业务服务
│       │   ├── system_control.py    # 系统控制服务
│       │   ├── file_manager.py      # 文件管理服务
│       │   ├── info_query.py        # 信息查询服务
│       │   ├── amap.py              # 高德地图服务
│       │   └── spa.py               # 生活服务推荐
│       ├── llm/               # LLM 客户端
│       └── tools/             # 工具系统
│
├── 📁 docs/                    # 文档
│   └── architecture/          # 架构设计文档
│
├── config.yaml                 # 主配置文件
├── .env.example               # 环境变量示例
└── README.md                  # 项目说明
```

---

## ⚙️ 配置说明

### 环境变量 (.env)

| 变量                | 说明              | 适用范围  |
| ------------------- | ----------------- | --------- |
| `LLM_PROVIDER`      | LLM 提供商        | 必填      |
| `LLM_MODEL`         | 模型名称          | 必填      |
| `DEEPSEEK_API_KEY`  | DeepSeek API Key  | deepseek  |
| `OPENAI_API_KEY`    | OpenAI API Key    | openai    |
| `ANTHROPIC_API_KEY` | Anthropic API Key | anthropic |
| `KIMI_API_KEY`      | Kimi API Key      | kimi      |
| ...                 | ...               | ...       |

### 配置文件 (config.yaml)

```yaml
# 网关配置
gateway:
  port: 18789 # WebSocket 端口
  httpPort: 18793 # HTTP API 端口

# Runner 配置
runner:
  port: 18790 # Runner 服务端口

# QQ 官方机器人配置
channels:
  qq-official:
    enabled: true
    appId: "你的AppID"
    appSecret: "你的AppSecret"
    trigger:
      group:
        at: true # 群聊是否需要 @机器人
        keyword: ["/"] # 触发关键词
      private:
        enabled: true # 私聊启用

# 高德地图服务
services:
  amap:
    enabled: true
    apiKey: "你的高德地图API密钥"
```

---

## 🛡️ 安全说明

### 权限控制

- PC 控制指令仅在本地执行，不会暴露到公网
- 文件管理有路径白名单限制
- 危险操作（删除文件、关机等）已移除

### 数据安全

- API 密钥存储在本地 `.env` 文件
- 不存储用户聊天记录
- 截图仅保存在本地指定目录

---

## 🛠️ 开发指南

### 添加新指令

1. 在 `runner/src/agent/runner.py` 中注册指令：

```python
self.command_engine.register_command(CommandDefinition(
    name="新指令",
    aliases=["alias1", "alias2"],
    description="指令描述",
    category=CommandCategory.SYSTEM,
    handler=lambda **kwargs: self._handle_new_command(kwargs.get('args', ''))
))
```

2. 实现处理函数：

```python
async def _handle_new_command(self, args: str) -> str:
    # 实现逻辑
    return "执行结果"
```

### 添加新服务

1. 继承 `BaseService` 基类：

```python
from src.core.service_registry import BaseService

class MyService(BaseService):
    async def initialize(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass
```

2. 在 `ServiceRegistry` 中注册：

```python
self.registry.register("my_service", MyService())
```

---

## 🐛 常见问题

### Q: 启动时报端口被占用？

```bash
# 查找占用端口的进程
netstat -ano | findstr 18790
# 结束进程
taskkill /PID <PID> /F
```

### Q: QQ 机器人无法连接？

- 检查 `config.yaml` 中的 `appId` 和 `appSecret` 是否正确
- 确认机器人已在 [QQ 开放平台](https://q.qq.com/) 启用
- 检查网络连接

### Q: 截图功能无法使用？

- 确保已安装 Pillow：`pip install Pillow`
- 检查截图目录是否有写入权限
- 目录不存在时会自动创建父目录

### Q: 音量控制无效？

- Windows 系统需要安装 pycaw：`pip install pycaw`
- 确保音频设备正常工作

---

## 📜 许可证

[MIT License](LICENSE)

---

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

### 提交规范

- 使用英文描述 commit 信息
- 提交前运行测试
- 遵循现有代码风格

---

## 🙏 致谢

- [QQ 官方机器人平台](https://q.qq.com/)
- [高德地图开放平台](https://lbs.amap.com/)
- [OpenClaw](https://github.com/yourusername/openclaw) - 架构参考

---

<p align="center">
  Made with ❤️ by ClawChat Team
</p>
