# QQ 官方机器人集成设计

## 背景

项目之前使用 NapCat (非官方 QQ 客户端) 接收消息，现在需要切换到 QQ 官方机器人。

## 架构

```
┌─────────────┐    WebSocket    ┌──────────┐    JSON-RPC    ┌────────┐
│ QQ 服务器   │ ───────────────→│ Gateway  │ ──────────────→│ Runner │
│ (api.sgroup.qq.com)           │  (18789)  │    (18790)     │        │
└─────────────┘                └──────────┘                └────────┘
```

## 实现

### 1. 获取凭证

在 `config.yaml` 中配置:
- `appId`: 机器人 AppID
- `appSecret`: 机器人 AppSecret

### 2. Gateway 实现

创建 `gateway/src/channels/qq-official/` 模块:

- `client.ts`: WebSocket 客户端
  - 获取网关地址 (GET /gateway)
  - 获取调用凭证 (POST /getAppAccessToken)
  - 连接 WebSocket
  - 处理心跳
  - 解析消息事件

- `index.ts`: 渠道适配器
  - 消息格式转换
  - 触发逻辑

### 3. 消息流程

1. Gateway 获取网关地址，连接 QQ WebSocket
2. 接收消息事件 (AT_MESSAGE, C2C_MESSAGE 等)
3. 转换为 UnifiedMessage
4. 发送给 Runner
5. Runner 调用 AI，返回响应
6. Gateway 被动回复消息到 QQ

### 4. 限制

- 官方机器人**不支持主动推送** (2025-04-21 政策调整)
- 仅支持**被动回复** (5分钟内回复有效)
- 支持群聊、私聊、频道

## 修改文件

- `config.yaml` - 添加 appId, appSecret
- `gateway/src/channels/qq-official/client.ts` - 新增
- `gateway/src/channels/qq-official/index.ts` - 新增
- `gateway/src/channels/qq-official/types.ts` - 新增
- `gateway/src/index.ts` - 注册新渠道
