# QQ 机器人反向 WebSocket 设计

## 背景

当前 Gateway 尝试通过正向 WebSocket 连接到 NapCat (`ws://127.0.0.1:6099/ws`)，但 NapCat 配置的是反向 WebSocket 模式（NapCat 主动连接到 Gateway:18789），导致连接失败并报 401 错误。

## 架构选择

采用**反向 WebSocket 模式**：
- Gateway 监听 18789 端口，作为 WebSocket 服务器
- NapCat 主动连接到 Gateway (ws://127.0.0.1:18789)
- 消息流向: NapCat → Gateway → Runner → AI → Gateway → NapCat

## 修改内容

### 1. config.yaml
- 移除 `wsEndpoint` 配置（不再需要正向连接）

### 2. QQChannel (gateway/src/channels/qq/index.ts)
- `wsEndpoint` 改为可选属性
- 无配置时不建立正向连接

### 3. QQClient (gateway/src/channels/qq/client.ts)
- `wsEndpoint` 改为可选
- 添加 `connected` 状态标志
- 发送消息前检查连接状态

### 4. ws.ts (gateway/src/server/ws.ts)
- 监听地址从 `127.0.0.1` 改为 `0.0.0.0`（允许外部连接）
- 添加 NapCat 连接日志

## 消息流程

```
┌─────────┐    反向 WS     ┌──────────┐    JSON-RPC    ┌────────┐
│ NapCat  │ ──────────────→│ Gateway  │ ──────────────→│ Runner │
│         │   (18789)      │          │    (18790)     │        │
└─────────┘                └──────────┘                └────────┘
                              ↑                              │
                              │                              │
                              └──────────────────────────────┘
                                   AI 响应消息
```
