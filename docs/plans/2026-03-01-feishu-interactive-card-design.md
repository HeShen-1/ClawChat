# 飞书交互式AI卡片功能设计

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**创建日期**: 2026-03-01
**状态**: 设计完成，待实现

---

## 一、功能概述

### 1.1 目标

为ClawChat飞书机器人实现交互式AI卡片功能，支持：

1. **对话快捷操作**：AI回复后显示"查看详情"、"继续对话"、"重新生成"等按钮
2. **指令引导菜单**：用户发送模糊指令后显示选项菜单
3. **通知卡片**：日报/提醒等内容卡片，支持"查看原文"、"分享到群"等操作

### 1.2 技术方案

采用**动态生成卡片 + HTTP回调**方案：
- 代码中动态构建卡片JSON，根据场景生成不同类型的交互卡片
- 通过HTTP回调端点接收飞书推送的 `card.action.trigger` 事件

---

## 二、架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         Gateway (TypeScript)                     │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐    ┌──────────────┐    ┌──────────────────┐   │
│  │ HTTP Server │───▶│ CardCallback │───▶│ CardActionHandler│   │
│  │  :18793     │    │   Handler    │    │                  │   │
│  └─────────────┘    └──────────────┘    └──────────────────┘   │
│         │                   │                     │             │
│         ▼                   ▼                     ▼             │
│  ┌─────────────┐    ┌──────────────┐    ┌──────────────────┐   │
│  │ /feishu/    │    │ CardBuilder  │    │ FeishuChannel    │   │
│  │ callback    │    │ (卡片生成器) │    │ (发送卡片)       │   │
│  └─────────────┘    └──────────────┘    └──────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ RPC
┌─────────────────────────────────────────────────────────────────┐
│                         Runner (Python)                          │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐    ┌──────────────┐    ┌────────────────┐    │
│  │ CardResponse │───▶│   AI Reply   │───▶│ ResponseParser │    │
│  │   Generator  │    │   Processor  │    │ (解析建议操作) │    │
│  └──────────────┘    └──────────────┘    └────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 数据流

```
1. 用户发送消息 → FeishuChannel → Router → Runner
2. Runner处理 → AI生成回复 + 建议操作
3. Runner返回 → Router → CardBuilder生成卡片
4. FeishuChannel发送卡片 → 用户看到带按钮的消息
5. 用户点击按钮 → 飞书服务器 → HTTP回调 /feishu/callback
6. CardCallbackHandler处理 → 执行对应动作
7. 如需继续对话 → 发送新消息到Runner → 循环
```

---

## 三、核心组件设计

### 3.1 卡片生成器 (CardBuilder)

**位置**: `gateway/src/channels/feishu/card-builder.ts`

**职责**: 动态生成三种类型的卡片

**接口设计**:

```typescript
export interface CardAction {
  type: 'button' | 'select_static' | 'select_person';
  text: string;
  action_id: string;
  value?: Record<string, any>;
  style?: 'primary' | 'default' | 'danger';
}

export interface CardConfig {
  type: 'chat' | 'guide' | 'notification';
  title: string;
  content: string;
  actions: CardAction[];
  metadata?: Record<string, any>;
}

export class CardBuilder {
  static buildChatCard(config: CardConfig): any;
  static buildGuideCard(config: CardConfig): any;
  static buildNotificationCard(config: CardConfig): any;
  static buildCard(config: CardConfig): any;
}
```

### 3.2 卡片回调处理器 (CardCallbackHandler)

**位置**: `gateway/src/channels/feishu/card-callback.ts`

**职责**: 处理飞书推送的 `card.action.trigger` 事件

**接口设计**:

```typescript
export interface CardCallbackEvent {
  type: 'card.action.trigger';
  token: string;
  action: {
    value: Record<string, any>;
    action_id: string;
  };
  open_message_id: string;
  open_id: string;
  tenant_key: string;
}

export class CardCallbackHandler {
  async handle(event: CardCallbackEvent): Promise<void>;
}
```

### 3.3 卡片动作处理器 (CardActionHandler)

**位置**: `gateway/src/channels/feishu/card-actions.ts`

**职责**: 定义各类按钮动作的处理逻辑

**动作类型**:

| action_id | 说明 | 处理逻辑 |
|-----------|------|---------|
| `view_detail` | 查看详情 | 发送详细内容 |
| `continue_chat` | 继续对话 | 保持上下文继续对话 |
| `regenerate` | 重新生成 | 重新请求AI生成回复 |
| `guide_*` | 引导菜单 | 根据选择执行对应功能 |
| `view_source` | 查看原文 | 打开原文链接 |
| `share_to_group` | 分享到群 | 选择群并发送消息 |
| `save_to_doc` | 保存到文档 | 保存内容到飞书文档 |

### 3.4 HTTP回调端点

**位置**: `gateway/src/server/http.ts` 扩展

**端点**: `POST /feishu/callback`

**处理流程**:
1. 接收飞书POST请求
2. 验证请求签名（可选，使用encryptKey）
3. 解析事件类型
4. 如果是 `card.action.trigger`，调用 CardCallbackHandler
5. 返回响应

---

## 四、卡片类型详细设计

### 4.1 对话快捷操作卡片

**触发场景**: AI回复后

**卡片结构**:

```json
{
  "config": {
    "wide_screen_mode": true
  },
  "elements": [
    {
      "tag": "div",
      "text": {
        "tag": "lark_md",
        "content": "已为您找到3家餐厅..."
      }
    },
    {
      "tag": "action",
      "actions": [
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "查看详情" },
          "type": "primary",
          "action_id": "view_detail",
          "value": { "query": "附近餐厅", "context": "..." }
        },
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "继续对话" },
          "type": "default",
          "action_id": "continue_chat",
          "value": { "session_id": "xxx" }
        },
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "重新生成" },
          "type": "default",
          "action_id": "regenerate",
          "value": { "original_query": "..." }
        }
      ]
    }
  ]
}
```

### 4.2 指令引导卡片

**触发场景**: 用户发送模糊指令（如 `/help`、`/`）

**卡片结构**:

```json
{
  "config": {
    "wide_screen_mode": true
  },
  "elements": [
    {
      "tag": "div",
      "text": {
        "tag": "lark_md",
        "content": "**请选择操作类型**\n您想执行什么操作？"
      }
    },
    {
      "tag": "action",
      "actions": [
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "🖥️ 系统控制" },
          "type": "primary",
          "action_id": "guide_system",
          "value": { "category": "system" }
        },
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "📁 文件管理" },
          "type": "primary",
          "action_id": "guide_file",
          "value": { "category": "file" }
        },
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "🗺️ 生活服务" },
          "type": "primary",
          "action_id": "guide_life",
          "value": { "category": "life" }
        }
      ]
    }
  ]
}
```

### 4.3 通知卡片

**触发场景**: 日报推送、提醒通知

**卡片结构**:

```json
{
  "config": {
    "wide_screen_mode": true
  },
  "header": {
    "title": {
      "tag": "plain_text",
      "content": "📰 AI每日日报"
    },
    "template": "blue"
  },
  "elements": [
    {
      "tag": "div",
      "text": {
        "tag": "lark_md",
        "content": "**📅 2026-03-01**\n\n🔥 AI热点资讯\n1. OpenAI发布GPT-5..."
      }
    },
    {
      "tag": "action",
      "actions": [
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "查看原文" },
          "type": "primary",
          "action_id": "view_source",
          "value": { "report_id": "xxx" }
        },
        {
          "tag": "button",
          "text": { "tag": "plain_text", "content": "分享到群" },
          "type": "default",
          "action_id": "share_to_group",
          "value": { "report_id": "xxx" }
        }
      ]
    }
  ]
}
```

---

## 五、文件结构

```
gateway/src/channels/feishu/
├── client.ts           # 已有：飞书API客户端
├── index.ts            # 已有：FeishuChannel（需扩展）
├── types.ts            # 已有：类型定义（需扩展）
├── card-builder.ts     # 新增：卡片生成器
├── card-callback.ts    # 新增：回调处理器
├── card-actions.ts     # 新增：动作处理器
└── card-templates.ts   # 新增：卡片模板常量

gateway/src/server/
└── http.ts             # 扩展：添加回调端点

gateway/src/config.ts   # 扩展：添加回调URL配置
```

---

## 六、配置扩展

### 6.1 config.yaml

```yaml
channels:
  feishu:
    enabled: true
    appId: "..."
    appSecret: "..."
    # 新增配置
    cardCallback:
      enabled: true
      path: "/feishu/callback"  # 回调路径
      port: 18793               # 回调端口（与httpPort相同）
```

### 6.2 飞书开放平台配置

需要在飞书开放平台配置：
1. **事件订阅**：添加 `card.action.trigger` 事件
2. **请求网址**：`http://your-domain:18793/feishu/callback`

---

## 七、错误处理

### 7.1 回调验证

- 验证请求来源（可选：使用签名验证）
- 验证事件类型
- 验证action_id有效性

### 7.2 异常处理

- 卡片发送失败：记录日志，降级为普通文本消息
- 动作处理失败：向用户发送错误提示
- 超时处理：设置合理的超时时间

---

## 八、测试计划

1. **单元测试**：CardBuilder各类型卡片生成
2. **集成测试**：回调端点接收和处理
3. **端到端测试**：用户点击按钮 → 收到响应

---

## 九、实现优先级

| 优先级 | 任务 | 预估工作量 |
|-------|------|-----------|
| P0 | CardBuilder基础框架 | 2h |
| P0 | HTTP回调端点 | 1h |
| P0 | 对话快捷操作卡片 | 2h |
| P1 | 指令引导卡片 | 1h |
| P1 | 通知卡片 | 1h |
| P2 | 动作处理器完善 | 2h |
| P2 | 错误处理和日志 | 1h |

---

**文档版本**: v1.0
**最后更新**: 2026-03-01
