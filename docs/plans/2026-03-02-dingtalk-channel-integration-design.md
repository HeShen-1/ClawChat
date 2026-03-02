# 钉钉机器人渠道集成设计文档

## 概述

本文档描述了在ClawChat项目中集成钉钉企业内部机器人渠道的设计方案。该集成将支持消息收发、交互卡片和多种触发方式，使用Stream模式（WebSocket长连接）接收消息。

## 需求分析

### 功能需求

1. **消息收发**
   - 接收用户消息（私聊、群聊@机器人）
   - 发送文本消息
   - 发送Markdown消息

2. **交互卡片**
   - 创建AI互动卡片
   - 流式更新卡片内容
   - 处理卡片按钮回调

3. **触发方式**
   - 群聊@触发
   - 命令前缀触发（如 `/`）
   - 关键词触发
   - 私聊全部响应

### 技术需求

- 使用钉钉官方Stream SDK (`dingtalk-stream`)
- 支持Client ID（AppKey）和Client Secret（AppSecret）认证
- 与现有架构保持一致（参考飞书渠道实现）

## 架构设计

### 整体架构

```
┌─────────────────┐    WebSocket     ┌─────────────────┐
│   钉钉平台API    │ ◄──────────────► │  DingtalkClient │
│  (Stream模式)   │                  │  (SDK封装)      │
└─────────────────┘                  └────────┬────────┘
                                              │ EventEmitter
                                              ▼
                                     ┌─────────────────┐
                                     │ DingtalkChannel │
                                     │  (消息标准化)    │
                                     └────────┬────────┘
                                              │
                                              ▼
                                     ┌─────────────────┐
                                     │    Router.ts    │
                                     │  (消息路由)      │
                                     └────────┬────────┘
                                              │ RPC
                                              ▼
                                     ┌─────────────────┐
                                     │     Runner      │
                                     │    (Python)     │
                                     └─────────────────┘
```

### 文件结构

```
gateway/src/channels/dingtalk/
├── client.ts          # 钉钉API客户端
│   - WebSocket连接管理（使用dingtalk-stream SDK）
│   - AccessToken获取与刷新
│   - 消息发送API封装
│   - 卡片创建与流式更新API
│
├── index.ts           # DingtalkChannel封装类
│   - 消息标准化（转换为统一消息格式）
│   - 触发条件判断
│   - 事件发射（message, card_action）
│
├── types.ts           # 类型定义
│   - DingtalkConfig 配置接口
│   - DingtalkMessageEvent 消息事件类型
│   - CardActionEvent 卡片动作类型
│   - UnifiedMessage 统一消息格式
│
├── card-builder.ts    # 卡片构建器
│   - AI卡片构建
│   - 流式更新数据构建
│   - 卡片状态管理
│
└── card-actions.ts    # 卡片动作处理器
    - 按钮回调处理
    - 动作路由
```

## 核心API

### 1. 认证API

```
POST /v1.0/oauth2/accessToken
请求：
{
  "appKey": "client_id",
  "appSecret": "client_secret"
}
响应：
{
  "accessToken": "xxx",
  "expireIn": 7200
}
```

### 2. 消息发送API

**单聊消息：**
```
POST /v1.0/robot/oToMessages/batchSend
请求：
{
  "robotCode": "dingxxx",
  "userIds": ["user_id"],
  "msgKey": "sampleText",
  "msgParam": "{\"content\":\"消息内容\"}"
}
```

**群聊消息：**
```
POST /v1.0/robot/groupMessages/send
请求：
{
  "robotCode": "dingxxx",
  "openConversationId": "group_id",
  "msgKey": "sampleMarkdown",
  "msgParam": "{\"title\":\"标题\",\"text\":\"内容\"}"
}
```

**消息类型（msgKey）：**
- `sampleText` - 文本消息
- `sampleMarkdown` - Markdown消息
- `sampleImageMsg` - 图片消息
- `sampleLink` - 链接消息

### 3. AI卡片API

**创建并投放卡片：**
```
POST /v1.0/card/instance/createAndDeliver
请求：
{
  "userId": "user_id",
  "cardTemplateId": "template_id",
  "outTrackId": "unique_card_id",
  "openSpaceId": "conversation_id",
  "cardData": {
    "cardParamMap": {
      "flowStatus": 2,
      "msgContent": ""
    }
  },
  "imGroupOpenDeliverModel": {
    "robotCode": "robot_code"
  }
}
```

**流式更新卡片：**
```
PUT /v1.0/card/streaming
请求：
{
  "outTrackId": "unique_card_id",
  "cardData": {
    "cardParamMap": {
      "flowStatus": 2,
      "msgContent": "更新的内容..."
    }
  },
  "isFinalize": false
}
```

### 4. AI卡片状态

| 状态 | flowStatus值 | 说明 |
|------|-------------|------|
| 处理中 | 1 | 功能排队或内容准备 |
| 输入中 | 2 | 流式输入时，边框有渐变动画 |
| 完成 | 3 | 内容生成结束 |
| 执行中 | 4 | 功能执行时 |
| 失败 | 5 | 异常情况 |

## 配置设计

### config.yaml

```yaml
channels:
  dingtalk:
    enabled: true
    clientId: ""              # 从.env读取
    clientSecret: ""          # 从.env读取
    robotCode: ""             # 与clientId相同
    corpId: ""                # 企业ID（可选）
    agentId: ""               # 应用ID（可选）
    trigger:
      group:
        at: true              # @触发
        keyword: []           # 关键词触发
        prefix: ["/"]         # 命令前缀触发
      private:
        enabled: true         # 私聊全部响应
    messageType: "markdown"   # markdown | card
    cardTemplateId: ""        # AI卡片模板ID（可选）
    cardTemplateKey: "msgContent"
```

### 环境变量

```env
DINGTALK_CLIENT_ID=your_client_id_here
DINGTALK_CLIENT_SECRET=your_client_secret_here
```

### 类型定义

```typescript
// config.ts 新增
export interface DingtalkTriggerConfig {
  group: {
    at: boolean;
    keyword: string[];
    prefix: string[];
  };
  private: {
    enabled: boolean;
  };
}

export interface DingtalkChannelConfig {
  enabled: boolean;
  clientId: string;
  clientSecret: string;
  robotCode?: string;
  corpId?: string;
  agentId?: string;
  trigger: DingtalkTriggerConfig;
  messageType?: 'markdown' | 'card';
  cardTemplateId?: string;
  cardTemplateKey?: string;
}
```

## 消息流转

### 消息接收流程

1. 钉钉平台通过Stream模式推送消息到Gateway
2. `DingtalkClient` 接收WebSocket消息
3. 解析消息内容，提取发送者、聊天信息
4. 发射 `message` 事件到 `DingtalkChannel`
5. `DingtalkChannel` 标准化消息格式
6. 检查触发条件，决定是否响应
7. 调用Router的 `handleMessage` 方法
8. Router通过RPC调用Runner处理消息
9. Runner返回响应内容
10. Gateway发送响应消息

### 触发条件判断

```typescript
private shouldRespond(message: UnifiedMessage): boolean {
  const trigger = this.config.trigger;
  
  // 私聊：检查是否启用全部响应
  if (message.chat.type === 'private') {
    return trigger?.private?.enabled ?? false;
  }
  
  // 群聊：检查触发条件
  const groupTrigger = trigger?.group;
  if (!groupTrigger) return false;
  
  // @触发
  if (groupTrigger.at && message.raw.atUsers?.some(u => u.dingtalkId === this.robotCode)) {
    return true;
  }
  
  // 命令前缀触发
  if (groupTrigger.prefix?.some(p => message.content.startsWith(p))) {
    return true;
  }
  
  // 关键词触发
  if (groupTrigger.keyword?.some(k => message.content.includes(k))) {
    return true;
  }
  
  return false;
}
```

## Router集成

### router.ts 修改

```typescript
// 新增导入
import { DingtalkChannel } from '../channels/dingtalk/index.js';

// 新增变量
let dingtalkChannel: DingtalkChannel | null = null;

// initRouter() 中新增
if (config.channels.dingtalk?.enabled) {
  dingtalkChannel = new DingtalkChannel(config.channels.dingtalk);
  dingtalkChannel.onMessage(async (msg) => {
    await handleMessage(msg, 'dingtalk');
  });
  dingtalkChannel.onCardAction(async (event) => {
    await dingtalkCardHandler!.handle(event);
  });
  await dingtalkChannel.connect();
  logInfo('Router', 'Dingtalk channel connected');
}

// handleMessage() 扩展 platform 类型
export async function handleMessage(
  message: any, 
  platform: 'qq' | 'feishu' | 'dingtalk'  // 新增 dingtalk
): Promise<void> {
  // ... 现有逻辑
}

// sendResponse() 扩展
async function sendResponse(platform, message, response, lastMsgId) {
  // ... 现有代码
  else if (platform === 'dingtalk' && dingtalkChannel) {
    return await dingtalkChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response
    );
  }
}

// 导出新增
export function getDingtalkChannel(): DingtalkChannel | null {
  return dingtalkChannel;
}
```

## 依赖

### package.json

```json
{
  "dependencies": {
    "dingtalk-stream": "^1.0.0"
  }
}
```

## 权限配置

在钉钉开发者后台需要开启以下权限：

1. **机器人权限**
   - `im.chat:read` - 读取会话消息
   - `im.chat:write` - 发送消息

2. **卡片权限**
   - `Card.Instance.Write` - 创建和投放卡片实例
   - `Card.Streaming.Write` - 对卡片进行流式更新

## 安全考虑

1. **凭证管理**
   - Client ID和Client Secret通过环境变量配置
   - 不在代码中硬编码敏感信息

2. **Token管理**
   - AccessToken自动刷新
   - Token过期前5分钟自动续期

3. **消息验证**
   - 验证消息来源
   - 过滤非法消息

## 测试计划

1. **单元测试**
   - 消息标准化测试
   - 触发条件判断测试
   - 卡片构建测试

2. **集成测试**
   - WebSocket连接测试
   - 消息收发测试
   - 卡片流式更新测试

3. **端到端测试**
   - 私聊对话测试
   - 群聊@触发测试
   - 命令前缀触发测试

## 参考资料

- [钉钉Stream模式文档](https://open.dingtalk.com/document/development/introduction-to-stream-mode)
- [钉钉机器人API文档](https://open.dingtalk.com/document/robots/robot-overview)
- [钉钉AI卡片文档](https://open.dingtalk.com/document/orgapp/typewriter-effect-streaming-ai-card)
- [dingtalk-stream-sdk-nodejs](https://github.com/open-dingtalk/dingtalk-stream-sdk-nodejs)
