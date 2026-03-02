# 飞书交互式AI卡片功能实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 为ClawChat飞书机器人实现交互式AI卡片功能，支持对话快捷操作、指令引导菜单和通知卡片三种场景。

**Architecture:** 在Gateway层扩展HTTP服务器接收飞书卡片回调，新增CardBuilder动态生成卡片JSON，CardCallbackHandler处理用户点击事件，通过FeishuChannel发送交互式卡片。

**Tech Stack:** TypeScript, 飞书开放平台API, HTTP回调, JSON卡片结构

---

## 模块一：类型定义扩展

### Task 1: 扩展飞书类型定义

**Files:**
- Modify: `gateway/src/channels/feishu/types.ts`

**Step 1: 添加卡片相关类型定义**

在 `types.ts` 文件末尾添加以下类型：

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

export interface CardCallbackResponse {
  code: number;
  msg: string;
  data?: {
    message_id: string;
  };
}

export interface FeishuCardConfig {
  enabled: boolean;
  path: string;
  port: number;
}
```

**Step 2: 验证文件修改**

Run: `cd gateway && npx tsc --noEmit`
Expected: 无类型错误

---

## 模块二：卡片生成器

### Task 2: 创建卡片模板常量

**Files:**
- Create: `gateway/src/channels/feishu/card-templates.ts`

**Step 1: 创建卡片模板文件**

```typescript
export const CARD_TEMPLATES = {
  chat: {
    config: {
      wide_screen_mode: true
    }
  },
  guide: {
    config: {
      wide_screen_mode: true
    }
  },
  notification: {
    config: {
      wide_screen_mode: true
    }
  }
};

export const ACTION_STYLES = {
  primary: 'primary',
  default: 'default',
  danger: 'danger'
} as const;

export const DEFAULT_CHAT_ACTIONS = [
  { action_id: 'view_detail', text: '查看详情', style: 'primary' as const },
  { action_id: 'continue_chat', text: '继续对话', style: 'default' as const },
  { action_id: 'regenerate', text: '重新生成', style: 'default' as const }
];

export const DEFAULT_GUIDE_ACTIONS = [
  { action_id: 'guide_system', text: '🖥️ 系统控制', style: 'primary' as const },
  { action_id: 'guide_file', text: '📁 文件管理', style: 'primary' as const },
  { action_id: 'guide_life', text: '🗺️ 生活服务', style: 'primary' as const },
  { action_id: 'guide_ai', text: '🤖 AI对话', style: 'primary' as const }
];
```

---

### Task 3: 创建卡片生成器

**Files:**
- Create: `gateway/src/channels/feishu/card-builder.ts`

**Step 1: 创建CardBuilder类**

```typescript
import { CardConfig, CardAction } from './types.js';
import { CARD_TEMPLATES, ACTION_STYLES, DEFAULT_CHAT_ACTIONS, DEFAULT_GUIDE_ACTIONS } from './card-templates.js';

export class CardBuilder {
  static buildCard(config: CardConfig): any {
    switch (config.type) {
      case 'chat':
        return this.buildChatCard(config);
      case 'guide':
        return this.buildGuideCard(config);
      case 'notification':
        return this.buildNotificationCard(config);
      default:
        return this.buildChatCard(config);
    }
  }

  static buildChatCard(config: CardConfig): any {
    const actions = config.actions.length > 0 
      ? config.actions 
      : DEFAULT_CHAT_ACTIONS.map(a => ({
          ...a,
          value: config.metadata || {}
        }));

    return {
      config: CARD_TEMPLATES.chat.config,
      elements: [
        {
          tag: 'div',
          text: {
            tag: 'lark_md',
            content: config.content
          }
        },
        {
          tag: 'action',
          actions: actions.map(action => this.buildButtonAction(action))
        }
      ]
    };
  }

  static buildGuideCard(config: CardConfig): any {
    const actions = config.actions.length > 0 
      ? config.actions 
      : DEFAULT_GUIDE_ACTIONS.map(a => ({
          ...a,
          value: config.metadata || {}
        }));

    return {
      config: CARD_TEMPLATES.guide.config,
      elements: [
        {
          tag: 'div',
          text: {
            tag: 'lark_md',
            content: `**${config.title}**\n${config.content}`
          }
        },
        {
          tag: 'action',
          actions: actions.map(action => this.buildButtonAction(action))
        }
      ]
    };
  }

  static buildNotificationCard(config: CardConfig): any {
    return {
      config: CARD_TEMPLATES.notification.config,
      header: {
        title: {
          tag: 'plain_text',
          content: config.title
        },
        template: 'blue'
      },
      elements: [
        {
          tag: 'div',
          text: {
            tag: 'lark_md',
            content: config.content
          }
        },
        ...(config.actions.length > 0 ? [{
          tag: 'action',
          actions: config.actions.map(action => this.buildButtonAction(action))
        }] : [])
      ]
    };
  }

  private static buildButtonAction(action: CardAction): any {
    return {
      tag: 'button',
      text: {
        tag: 'plain_text',
        content: action.text
      },
      type: action.style || ACTION_STYLES.default,
      action_id: action.action_id,
      value: action.value || {}
    };
  }

  static buildQuickReplyCard(content: string, suggestions: string[], metadata?: Record<string, any>): any {
    const actions: CardAction[] = suggestions.map((text, index) => ({
      type: 'button' as const,
      text,
      action_id: `quick_reply_${index}`,
      value: { query: text, ...metadata },
      style: 'default' as const
    }));

    return this.buildChatCard({
      type: 'chat',
      title: '',
      content,
      actions,
      metadata
    });
  }
}
```

**Step 2: 验证编译**

Run: `cd gateway && npx tsc --noEmit`
Expected: 无编译错误

---

## 模块三：卡片动作处理器

### Task 4: 创建卡片动作处理器

**Files:**
- Create: `gateway/src/channels/feishu/card-actions.ts`

**Step 1: 创建CardActionHandler类**

```typescript
import { FeishuChannel } from './index.js';
import { CardCallbackEvent } from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

export type CardActionHandlerFn = (
  event: CardCallbackEvent,
  channel: FeishuChannel
) => Promise<void>;

export class CardActionHandler {
  private handlers: Map<string, CardActionHandlerFn> = new Map();
  private channel: FeishuChannel;

  constructor(channel: FeishuChannel) {
    this.channel = channel;
    this.registerDefaultHandlers();
  }

  private registerDefaultHandlers(): void {
    this.register('view_detail', this.handleViewDetail.bind(this));
    this.register('continue_chat', this.handleContinueChat.bind(this));
    this.register('regenerate', this.handleRegenerate.bind(this));
    this.register('guide_system', this.handleGuideSystem.bind(this));
    this.register('guide_file', this.handleGuideFile.bind(this));
    this.register('guide_life', this.handleGuideLife.bind(this));
    this.register('guide_ai', this.handleGuideAI.bind(this));
    this.register('view_source', this.handleViewSource.bind(this));
    this.register('share_to_group', this.handleShareToGroup.bind(this));
  }

  register(actionId: string, handler: CardActionHandlerFn): void {
    this.handlers.set(actionId, handler);
    logInfo('CardActionHandler', `Registered handler for action: ${actionId}`);
  }

  async handle(event: CardCallbackEvent): Promise<void> {
    const actionId = event.action.action_id;
    const handler = this.handlers.get(actionId);

    if (handler) {
      logInfo('CardActionHandler', 'Executing handler', { actionId, open_id: event.open_id });
      await handler(event, this.channel);
    } else {
      logError('CardActionHandler', 'No handler found for action', { actionId });
      await this.handleUnknownAction(event);
    }
  }

  private async handleViewDetail(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const value = event.action.value;
    const detailContent = `**详细信息**\n\n${JSON.stringify(value, null, 2)}`;
    
    await channel.sendMessage(
      event.open_id,
      'private',
      detailContent
    );
  }

  private async handleContinueChat(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    await channel.sendMessage(
      event.open_id,
      'private',
      '请继续输入您的问题，我会为您解答。'
    );
  }

  private async handleRegenerate(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const value = event.action.value;
    const originalQuery = value?.original_query || value?.query;
    
    if (originalQuery) {
      await channel.sendMessage(
        event.open_id,
        'private',
        `正在重新生成回复: "${originalQuery}"\n\n请稍候...`
      );
    } else {
      await channel.sendMessage(
        event.open_id,
        'private',
        '无法获取原始问题，请重新输入。'
      );
    }
  }

  private async handleGuideSystem(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**🖥️ 系统控制功能**

可用指令：
• /锁屏 - 锁定电脑屏幕
• /音量 50 - 设置音量（0-100）
• /静音 - 切换静音状态
• /系统状态 - 查看系统资源使用情况
• /电池状态 - 查看电池信息
• /截图 - 截取屏幕

请输入指令或直接告诉我您想做什么。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleGuideFile(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**📁 文件管理功能**

可用指令：
• /文件列表 D:/ - 查看目录文件列表
• /创建文件夹 路径 - 创建新文件夹
• /下载 URL - 下载文件到电脑

请输入指令或直接告诉我您想做什么。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleGuideLife(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**🗺️ 生活服务功能**

可用指令：
• /设置位置 地址 - 设置当前位置
• /上网 - 搜索附近网吧
• /吃饭 - 搜索附近餐厅
• /娱乐 - 搜索娱乐场所
• /洗脚 - 搜索洗浴按摩场所

请先设置位置，然后告诉我您需要什么服务。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleGuideAI(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**🤖 AI对话功能**

您可以直接与我对话，我会：
• 回答您的问题
• 帮您分析问题
• 提供建议和方案
• 翻译文本
• 整理会议纪要

请直接输入您想问的问题。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleViewSource(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const value = event.action.value;
    const sourceUrl = value?.url || value?.source_url;
    
    if (sourceUrl) {
      await channel.sendMessage(
        event.open_id,
        'private',
        `原文链接: ${sourceUrl}`
      );
    } else {
      await channel.sendMessage(
        event.open_id,
        'private',
        '暂无原文链接'
      );
    }
  }

  private async handleShareToGroup(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    await channel.sendMessage(
      event.open_id,
      'private',
      '分享功能开发中，敬请期待...'
    );
  }

  private async handleUnknownAction(event: CardCallbackEvent): Promise<void> {
    logError('CardActionHandler', 'Unknown action received', {
      action_id: event.action.action_id,
      value: event.action.value
    });

    await this.channel.sendMessage(
      event.open_id,
      'private',
      '抱歉，该功能暂不支持。'
    );
  }

  getRegisteredActions(): string[] {
    return Array.from(this.handlers.keys());
  }
}
```

---

## 模块四：卡片回调处理器

### Task 5: 创建卡片回调处理器

**Files:**
- Create: `gateway/src/channels/feishu/card-callback.ts`

**Step 1: 创建CardCallbackHandler类**

```typescript
import { CardCallbackEvent, CardCallbackResponse } from './types.js';
import { CardActionHandler } from './card-actions.js';
import { FeishuChannel } from './index.js';
import { logInfo, logError } from '../../utils/logger.js';

export class CardCallbackHandler {
  private actionHandler: CardActionHandler;
  private channel: FeishuChannel;

  constructor(channel: FeishuChannel) {
    this.channel = channel;
    this.actionHandler = new CardActionHandler(channel);
  }

  async handleCallback(body: any): Promise<CardCallbackResponse> {
    try {
      logInfo('CardCallbackHandler', 'Received callback', {
        type: body.type,
        action_id: body.action?.action_id
      });

      if (body.type !== 'card.action.trigger') {
        return { code: 0, msg: 'Not a card action event' };
      }

      const event: CardCallbackEvent = {
        type: body.type,
        token: body.token || '',
        action: {
          value: body.action?.value || {},
          action_id: body.action?.action_id || ''
        },
        open_message_id: body.open_message_id || '',
        open_id: body.open_id || '',
        tenant_key: body.tenant_key || ''
      };

      await this.actionHandler.handle(event);

      return { code: 0, msg: 'success' };
    } catch (error) {
      logError('CardCallbackHandler', 'Error handling callback', {
        error: String(error),
        body: JSON.stringify(body).substring(0, 500)
      });

      return { code: -1, msg: 'Internal error' };
    }
  }

  getActionHandler(): CardActionHandler {
    return this.actionHandler;
  }
}
```

---

## 模块五：HTTP回调端点

### Task 6: 扩展HTTP服务器

**Files:**
- Modify: `gateway/src/server/http.ts`

**Step 1: 添加飞书回调端点**

将 `http.ts` 替换为以下内容：

```typescript
import http, { IncomingMessage, ServerResponse } from 'http';
import { CardCallbackHandler } from '../channels/feishu/card-callback.js';
import { FeishuChannel } from '../channels/feishu/index.js';
import { logInfo, logError } from '../utils/logger.js';

let cardCallbackHandler: CardCallbackHandler | null = null;

export function setCardCallbackHandler(handler: CardCallbackHandler): void {
  cardCallbackHandler = handler;
}

export async function startHttpServer(port: number): Promise<void> {
  const server = http.createServer(async (req: IncomingMessage, res: ServerResponse) => {
    const url = req.url || '/';
    
    if (url === '/health') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ status: 'ok' }));
      return;
    }
    
    if (url === '/feishu/callback' && req.method === 'POST') {
      await handleFeishuCallback(req, res);
      return;
    }
    
    res.writeHead(404);
    res.end('Not Found');
  });
  
  return new Promise((resolve, reject) => {
    server.on('error', (err: NodeJS.ErrnoException) => {
      if (err.code === 'EADDRINUSE') {
        console.error(`Port ${port} is already in use. Trying ${port + 1}...`);
        server.listen(port + 1, () => {
          console.log(`HTTP server running on port ${port + 1}`);
          resolve();
        });
      } else {
        reject(err);
      }
    });
    
    server.listen(port, () => {
      console.log(`HTTP server running on port ${port}`);
      resolve();
    });
  });
}

async function handleFeishuCallback(req: IncomingMessage, res: ServerResponse): Promise<void> {
  try {
    const body = await readRequestBody(req);
    
    logInfo('HTTP', 'Feishu callback received', {
      content_length: body.length
    });
    
    const parsedBody = JSON.parse(body);
    
    if (parsedBody.type === 'url_verification') {
      const challenge = parsedBody.challenge || '';
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ challenge }));
      logInfo('HTTP', 'URL verification completed', { challenge });
      return;
    }
    
    if (!cardCallbackHandler) {
      logError('HTTP', 'Card callback handler not initialized');
      res.writeHead(500, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ code: -1, msg: 'Handler not initialized' }));
      return;
    }
    
    const result = await cardCallbackHandler.handleCallback(parsedBody);
    
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(result));
    
  } catch (error) {
    logError('HTTP', 'Error handling feishu callback', { error: String(error) });
    res.writeHead(500, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ code: -1, msg: 'Internal server error' }));
  }
}

function readRequestBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', (chunk) => {
      body += chunk.toString();
    });
    req.on('end', () => {
      resolve(body);
    });
    req.on('error', (error) => {
      reject(error);
    });
  });
}
```

---

## 模块六：集成到主流程

### Task 7: 扩展FeishuChannel

**Files:**
- Modify: `gateway/src/channels/feishu/index.ts`

**Step 1: 添加发送卡片方法**

在 `FeishuChannel` 类中添加以下方法：

```typescript
async sendInteractiveCard(
  targetId: string,
  targetType: 'private' | 'group',
  cardContent: any
): Promise<string | null> {
  try {
    const receiveIdType = targetType === 'private' ? 'open_id' : 'chat_id';
    
    const response = await this.client['sendCardMessage'](
      targetId,
      receiveIdType,
      cardContent.header?.title?.content || '',
      cardContent.elements || []
    );
    
    if (response) {
      logInfo('FeishuChannel', 'Interactive card sent', {
        targetId,
        targetType
      });
    }
    
    return response;
  } catch (error) {
    logError('FeishuChannel', 'Failed to send interactive card', {
      error: String(error),
      targetId
    });
    return null;
  }
}
```

**Step 2: 在client.ts中添加sendCardMessage方法（如果不存在）**

检查 `client.ts` 中是否已有 `sendCardMessage` 方法。如果没有，添加以下方法：

```typescript
async sendCardMessage(
  receiveId: string,
  receiveIdType: 'open_id' | 'chat_id',
  title: string,
  elements: any[]
): Promise<string | null> {
  try {
    const card = {
      config: {
        wide_screen_mode: true
      },
      header: title ? {
        title: {
          tag: 'plain_text',
          content: title
        },
        template: 'blue'
      } : undefined,
      elements: elements
    };

    const response = await axios.post(
      `${this.baseUrl}/im/v1/messages?receive_id_type=${receiveIdType}`,
      {
        receive_id: receiveId,
        msg_type: 'interactive',
        content: JSON.stringify(card)
      },
      {
        headers: {
          'Authorization': `Bearer ${this.tenantAccessToken}`,
          'Content-Type': 'application/json'
        }
      }
    );

    if (response.data.code !== 0) {
      logError('FeishuClient', 'Failed to send card', {
        code: response.data.code,
        msg: response.data.msg
      });
      return null;
    }

    return response.data.data?.message_id || null;
  } catch (error) {
    logError('FeishuClient', 'Failed to send card message', { error: String(error) });
    return null;
  }
}
```

---

### Task 8: 初始化卡片回调处理器

**Files:**
- Modify: `gateway/src/index.ts`

**Step 1: 更新主入口文件**

```typescript
import { startWsServer } from './server/ws.js';
import { startHttpServer, setCardCallbackHandler } from './server/http.js';
import { loadConfig } from './config.js';
import { initRouter, getFeishuChannel } from './core/router.js';
import { CardCallbackHandler } from './channels/feishu/card-callback.js';

async function main() {
  const config = loadConfig();
  
  await startWsServer(config.gateway.port);
  await startHttpServer(config.gateway.httpPort);
  await initRouter();
  
  const feishuChannel = getFeishuChannel();
  if (feishuChannel) {
    const cardCallbackHandler = new CardCallbackHandler(feishuChannel);
    setCardCallbackHandler(cardCallbackHandler);
    console.log('Card callback handler initialized');
  }
  
  console.log('Gateway started');
}

main().catch(console.error);
```

---

## 模块七：路由层集成

### Task 9: 扩展路由器支持卡片消息

**Files:**
- Modify: `gateway/src/core/router.ts`

**Step 1: 导入CardBuilder**

在文件顶部添加导入：

```typescript
import { CardBuilder } from '../channels/feishu/card-builder.js';
```

**Step 2: 添加发送卡片的辅助函数**

在 `router.ts` 中添加：

```typescript
async function sendCardResponse(
  platform: 'feishu',
  message: any,
  content: string,
  suggestions?: string[]
): Promise<string | null> {
  if (platform !== 'feishu' || !feishuChannel) {
    return null;
  }

  if (suggestions && suggestions.length > 0) {
    const card = CardBuilder.buildQuickReplyCard(
      content,
      suggestions,
      { original_query: message.content, session_id: message.chat.id }
    );
    
    return await feishuChannel.sendInteractiveCard(
      message.chat.id,
      message.chat.type,
      card
    );
  }

  return null;
}
```

---

## 模块八：配置扩展

### Task 10: 更新配置类型

**Files:**
- Modify: `gateway/src/config.ts`

**Step 1: 添加卡片回调配置类型**

在 `FeishuChannelConfig` 接口中添加：

```typescript
export interface FeishuChannelConfig {
  enabled: boolean;
  appId: string;
  appSecret: string;
  domain?: 'feishu' | 'lark';
  dailyReport?: {
    enabled: boolean;
    targetUserId: string;
    schedule: string;
  };
  cardCallback?: {
    enabled: boolean;
    path: string;
    port: number;
  };
}
```

---

## 模块九：测试验证

### Task 11: 编译验证

**Step 1: 检查TypeScript编译**

Run: `cd gateway && npx tsc --noEmit`
Expected: 无编译错误

**Step 2: 构建项目**

Run: `cd gateway && npm run build`
Expected: 构建成功

---

### Task 12: 功能测试

**Step 1: 启动Gateway**

Run: `cd gateway && npm run dev`
Expected: Gateway启动成功，显示 "Card callback handler initialized"

**Step 2: 测试回调端点**

Run: `curl -X POST http://localhost:18793/feishu/callback -H "Content-Type: application/json" -d '{"type":"url_verification","challenge":"test123"}'`
Expected: 返回 `{"challenge":"test123"}`

---

## 验证清单

| 验证项 | 验证方法 | 预期结果 |
|-------|---------|---------|
| TypeScript编译 | `npx tsc --noEmit` | 无错误 |
| Gateway启动 | `npm run dev` | 启动成功 |
| 回调端点可访问 | curl测试 | 返回正确响应 |
| 卡片生成 | 单元测试 | 生成正确JSON |
| 按钮点击处理 | 集成测试 | 执行对应动作 |

---

**文档版本**: v1.0
**创建日期**: 2026-03-01
**最后更新**: 2026-03-01
