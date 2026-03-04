# 钉钉机器人渠道集成实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 实现钉钉企业内部机器人渠道集成，支持消息收发、交互卡片和多种触发方式。

**Architecture:** 使用钉钉官方Stream SDK建立WebSocket连接接收消息，封装DingtalkClient和DingtalkChannel类，遵循现有飞书渠道的架构模式，通过Router集成到ClawChat系统。

**Tech Stack:** TypeScript, dingtalk-stream SDK, axios, EventEmitter

---

## Task 1: 添加依赖和类型定义

**Files:**
- Modify: `gateway/package.json`
- Create: `gateway/src/channels/dingtalk/types.ts`

**Step 1: 添加dingtalk-stream依赖**

修改 `gateway/package.json`:

```json
{
  "dependencies": {
    "@larksuiteoapi/node-sdk": "^1.59.0",
    "axios": "^1.13.5",
    "dingtalk-stream": "^1.0.0",
    "dotenv": "^16.3.1",
    "uuid": "^9.0.1",
    "ws": "^8.16.0",
    "yaml": "^2.3.4"
  }
}
```

**Step 2: 安装依赖**

Run: `cd gateway && npm install`

Expected: 依赖安装成功

**Step 3: 创建类型定义文件**

创建 `gateway/src/channels/dingtalk/types.ts`:

```typescript
import { v4 as uuidv4 } from 'uuid';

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

export interface DingtalkMessageEvent {
  type: string;
  msgId: string;
  conversationId: string;
  conversationType: '1' | '2';
  senderId: string;
  senderNick?: string;
  senderCorpId?: string;
  createTime: number;
  content: string;
  contentType: string;
  atUsers?: Array<{
    dingtalkId: string;
    staffId?: string;
  }>;
  raw: any;
}

export interface UnifiedMessage {
  id: string;
  platform: 'dingtalk';
  type: 'text' | 'markdown' | 'interactive';
  content: string;
  sender: {
    id: string;
    name: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  timestamp: number;
  raw: DingtalkMessageEvent;
}

export interface CardActionEvent {
  actionId: string;
  value: Record<string, any>;
  sender: {
    id: string;
    name: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  outTrackId: string;
  raw: any;
}

export interface AccessTokenResponse {
  accessToken: string;
  expireIn: number;
}

export interface SendMessageResponse {
  processQueryKeys: string[];
}

export interface CardData {
  flowStatus: number;
  msgContent: string;
  [key: string]: any;
}
```

**Step 4: 提交类型定义**

```bash
git add gateway/package.json gateway/src/channels/dingtalk/types.ts
git commit -m "feat(dingtalk): add types and dependencies"
```

---

## Task 2: 实现DingtalkClient核心类

**Files:**
- Create: `gateway/src/channels/dingtalk/client.ts`

**Step 1: 创建client.ts基础结构**

创建 `gateway/src/channels/dingtalk/client.ts`:

```typescript
import axios from 'axios';
import { EventEmitter } from 'events';
import { 
  DingtalkChannelConfig, 
  DingtalkMessageEvent,
  AccessTokenResponse,
  SendMessageResponse,
  CardData
} from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

const DINGTALK_API = 'https://api.dingtalk.com';

export class DingtalkClient extends EventEmitter {
  private config: DingtalkChannelConfig;
  private accessToken: string = '';
  private tokenExpiry: number = 0;
  private wsClient: any = null;

  constructor(config: DingtalkChannelConfig) {
    super();
    this.config = config;
  }

  async connect(): Promise<void> {
    await this.refreshAccessToken();
    await this.startStream();
    logInfo('DingtalkClient', 'Connected to Dingtalk');
  }

  async disconnect(): Promise<void> {
    if (this.wsClient) {
      try {
        await this.wsClient.stop();
      } catch (e) {
      }
    }
    this.accessToken = '';
    logInfo('DingtalkClient', 'Disconnected');
  }

  private async refreshAccessToken(): Promise<void> {
    try {
      const response = await axios.post(
        `${DINGTALK_API}/v1.0/oauth2/accessToken`,
        {
          appKey: this.config.clientId,
          appSecret: this.config.clientSecret,
        }
      );

      const data = response.data as AccessTokenResponse;
      this.accessToken = data.accessToken;
      this.tokenExpiry = Date.now() + (data.expireIn - 300) * 1000;

      logInfo('DingtalkClient', 'Token refreshed', { 
        expires_in: data.expireIn 
      });

      setTimeout(
        () => this.refreshAccessToken(), 
        data.expireIn * 1000 - 300000
      );
    } catch (error) {
      logError('DingtalkClient', 'Failed to refresh token', { error: String(error) });
      throw error;
    }
  }

  private async startStream(): Promise<void> {
    logInfo('DingtalkClient', 'Starting Stream connection...');

    try {
      const { default: DWClient } = await import('dingtalk-stream');
      
      const client = new DWClient({
        clientId: this.config.clientId,
        clientSecret: this.config.clientSecret,
        logger: {
          info: (...args: any[]) => logInfo('DingtalkStream', ...args),
          error: (...args: any[]) => logError('DingtalkStream', ...args),
        },
      });

      client.registerAllEvent((event: any) => {
        this.handleStreamEvent(event);
      });

      await client.start();
      this.wsClient = client;
      logInfo('DingtalkClient', 'Stream connected');
    } catch (error) {
      logError('DingtalkClient', 'Stream connection failed', { 
        error: String(error) 
      });
      throw error;
    }
  }

  private handleStreamEvent(event: any): void {
    logInfo('DingtalkClient', 'Stream event received', {
      type: event.type,
      data: JSON.stringify(event.data).substring(0, 200)
    });

    if (event.type === 'chat') {
      this.handleMessage(event.data);
    } else if (event.type === 'card') {
      this.handleCardAction(event.data);
    }
  }

  private handleMessage(data: any): void {
    try {
      const messageEvent: DingtalkMessageEvent = {
        type: 'chat',
        msgId: data.msgId || '',
        conversationId: data.conversationId || '',
        conversationType: data.conversationType || '1',
        senderId: data.senderId || '',
        senderNick: data.senderNick,
        senderCorpId: data.senderCorpId,
        createTime: data.createTime || Date.now(),
        content: data.content || '',
        contentType: data.contentType || 'text',
        atUsers: data.atUsers,
        raw: data,
      };

      this.emit('message', messageEvent);
    } catch (error) {
      logError('DingtalkClient', 'Failed to parse message', { error: String(error) });
    }
  }

  private handleCardAction(data: any): void {
    try {
      const cardEvent = {
        actionId: data.actionId || '',
        value: data.value || {},
        sender: {
          id: data.userId || '',
          name: data.userNick || '',
        },
        chat: {
          id: data.conversationId || '',
          type: data.conversationType === '1' ? 'private' : 'group',
        },
        outTrackId: data.outTrackId || '',
        raw: data,
      };

      this.emit('card_action', cardEvent);
    } catch (error) {
      logError('DingtalkClient', 'Failed to parse card action', { error: String(error) });
    }
  }

  async sendPrivateMessage(
    userId: string, 
    content: string, 
    msgKey: string = 'sampleText'
  ): Promise<string | null> {
    try {
      let msgParam: string;
      
      if (msgKey === 'sampleMarkdown') {
        msgParam = JSON.stringify({ title: '', text: content });
      } else {
        msgParam = JSON.stringify({ content });
      }

      const response = await axios.post(
        `${DINGTALK_API}/v1.0/robot/oToMessages/batchSend`,
        {
          robotCode: this.config.robotCode || this.config.clientId,
          userIds: [userId],
          msgKey,
          msgParam,
        },
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      const data = response.data as SendMessageResponse;
      logInfo('DingtalkClient', 'Private message sent', { userId, msgKey });
      return data.processQueryKeys?.[0] || null;
    } catch (error) {
      logError('DingtalkClient', 'Failed to send private message', { error: String(error) });
      return null;
    }
  }

  async sendGroupMessage(
    conversationId: string, 
    content: string, 
    msgKey: string = 'sampleText'
  ): Promise<string | null> {
    try {
      let msgParam: string;
      
      if (msgKey === 'sampleMarkdown') {
        msgParam = JSON.stringify({ title: '', text: content });
      } else {
        msgParam = JSON.stringify({ content });
      }

      const response = await axios.post(
        `${DINGTALK_API}/v1.0/robot/groupMessages/send`,
        {
          robotCode: this.config.robotCode || this.config.clientId,
          openConversationId: conversationId,
          msgKey,
          msgParam,
        },
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      const data = response.data as SendMessageResponse;
      logInfo('DingtalkClient', 'Group message sent', { conversationId, msgKey });
      return data.processQueryKeys?.[0] || null;
    } catch (error) {
      logError('DingtalkClient', 'Failed to send group message', { error: String(error) });
      return null;
    }
  }

  async createCard(
    userId: string,
    conversationId: string,
    conversationType: '1' | '2',
    cardData: CardData,
    outTrackId: string
  ): Promise<string | null> {
    try {
      const response = await axios.post(
        `${DINGTALK_API}/v1.0/card/instance/createAndDeliver`,
        {
          userId,
          cardTemplateId: this.config.cardTemplateId || '382e4302-551d-4880-bf29-a30acfab2e71.schema',
          outTrackId,
          openSpaceId: conversationId,
          cardData: {
            cardParamMap: cardData,
          },
          imGroupOpenSpaceModel: conversationType === '2' ? {
            supportForward: true,
          } : undefined,
          imGroupOpenDeliverModel: conversationType === '2' ? {
            robotCode: this.config.robotCode || this.config.clientId,
          } : undefined,
          imSingleOpenDeliverModel: conversationType === '1' ? {
            robotCode: this.config.robotCode || this.config.clientId,
          } : undefined,
        },
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      logInfo('DingtalkClient', 'Card created', { outTrackId });
      return outTrackId;
    } catch (error) {
      logError('DingtalkClient', 'Failed to create card', { error: String(error) });
      return null;
    }
  }

  async updateCard(
    outTrackId: string,
    cardData: CardData,
    isFinalize: boolean = false
  ): Promise<boolean> {
    try {
      await axios.put(
        `${DINGTALK_API}/v1.0/card/streaming`,
        {
          outTrackId,
          cardData: {
            cardParamMap: cardData,
          },
          isFinalize,
        },
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      logInfo('DingtalkClient', 'Card updated', { outTrackId, isFinalize });
      return true;
    } catch (error) {
      logError('DingtalkClient', 'Failed to update card', { error: String(error) });
      return false;
    }
  }
}
```

**Step 2: 提交client.ts**

```bash
git add gateway/src/channels/dingtalk/client.ts
git commit -m "feat(dingtalk): implement DingtalkClient with Stream support"
```

---

## Task 3: 实现DingtalkChannel封装类

**Files:**
- Create: `gateway/src/channels/dingtalk/index.ts`

**Step 1: 创建index.ts**

创建 `gateway/src/channels/dingtalk/index.ts`:

```typescript
import { v4 as uuidv4 } from 'uuid';
import { DingtalkClient } from './client.js';
import { 
  DingtalkChannelConfig, 
  DingtalkMessageEvent, 
  UnifiedMessage, 
  CardActionEvent 
} from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

const HELP_TEXT = `🤖 ClawChat AI助手

可用指令：
/help - 显示帮助信息
/status - 查看系统状态

💡 提示：直接发送消息即可与我对话`;

export class DingtalkChannel {
  private client: DingtalkClient;
  private config: DingtalkChannelConfig;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;
  private cardActionHandler: ((event: CardActionEvent) => void) | null = null;
  private robotCode: string;

  constructor(config: DingtalkChannelConfig) {
    this.config = config;
    this.robotCode = config.robotCode || config.clientId;
    this.client = new DingtalkClient(config);
  }

  async connect(): Promise<void> {
    await this.client.connect();
    this.client.on('message', (event: DingtalkMessageEvent) => {
      logInfo('DingtalkChannel', 'Message event received', {
        msgId: event.msgId,
        conversationType: event.conversationType,
      });
      const unified = this.normalize(event);
      if (this.shouldRespond(unified)) {
        if (this.messageHandler) {
          this.messageHandler(unified);
        }
      }
    });
    this.client.on('card_action', (event: CardActionEvent) => {
      logInfo('DingtalkChannel', 'Card action received', {
        actionId: event.actionId,
      });
      if (this.cardActionHandler) {
        this.cardActionHandler(event);
      }
    });
    logInfo('DingtalkChannel', 'Channel connected');
  }

  async disconnect(): Promise<void> {
    await this.client.disconnect();
    logInfo('DingtalkChannel', 'Channel disconnected');
  }

  onMessage(handler: (msg: UnifiedMessage) => void): void {
    this.messageHandler = handler;
  }

  onCardAction(handler: (event: CardActionEvent) => void): void {
    this.cardActionHandler = handler;
  }

  async sendMessage(
    targetId: string, 
    targetType: 'private' | 'group', 
    content: string
  ): Promise<string | null> {
    if (content === '/help' || content === '/帮助') {
      content = HELP_TEXT;
    }

    try {
      const msgKey = this.detectMessageType(content);
      
      let messageId: string | null;
      if (targetType === 'private') {
        messageId = await this.client.sendPrivateMessage(targetId, content, msgKey);
      } else {
        messageId = await this.client.sendGroupMessage(targetId, content, msgKey);
      }
      
      logInfo('DingtalkChannel', 'Message sent', { 
        targetId, 
        targetType, 
        msgKey 
      });
      
      return messageId;
    } catch (error) {
      logError('DingtalkChannel', 'Failed to send message', { 
        error: String(error),
        targetId,
        targetType 
      });
      return null;
    }
  }

  private detectMessageType(content: string): string {
    const hasMarkdown = content.includes('**') || 
                        content.includes('*') || 
                        content.includes('`') || 
                        content.includes('#') || 
                        content.startsWith('- ') || 
                        content.startsWith('* ') || 
                        /^\d+\.\s/.test(content);
    
    return hasMarkdown ? 'sampleMarkdown' : 'sampleText';
  }

  async sendCardMessage(
    targetId: string,
    targetType: 'private' | 'group',
    content: string,
    flowStatus: number = 2
  ): Promise<string | null> {
    const outTrackId = uuidv4();
    const cardData = {
      flowStatus,
      msgContent: content,
    };

    const conversationType = targetType === 'private' ? '1' : '2';
    const result = await this.client.createCard(
      '',  // userId can be empty for group
      targetId,
      conversationType,
      cardData,
      outTrackId
    );

    return result;
  }

  async updateCardMessage(
    outTrackId: string,
    content: string,
    flowStatus: number = 2,
    isFinalize: boolean = false
  ): Promise<boolean> {
    const cardData = {
      flowStatus,
      msgContent: content,
    };

    return await this.client.updateCard(outTrackId, cardData, isFinalize);
  }

  private normalize(event: DingtalkMessageEvent): UnifiedMessage {
    let content = event.content;
    
    try {
      const parsed = JSON.parse(content);
      if (parsed.text) {
        content = parsed.text;
      } else if (parsed.content) {
        content = parsed.content;
      }
    } catch {
    }

    if (event.atUsers && event.atUsers.length > 0) {
      for (const atUser of event.atUsers) {
        content = content.replace(new RegExp(`@${atUser.dingtalkId}\\s*`, 'g'), '').trim();
      }
    }

    return {
      id: event.msgId || uuidv4(),
      platform: 'dingtalk',
      type: 'text',
      sender: {
        id: event.senderId,
        name: event.senderNick || event.senderId,
      },
      chat: {
        id: event.conversationType === '1' ? event.senderId : event.conversationId,
        type: event.conversationType === '1' ? 'private' : 'group',
      },
      content: content,
      timestamp: event.createTime,
      raw: event,
    };
  }

  private shouldRespond(message: UnifiedMessage): boolean {
    const trigger = this.config.trigger;
    
    if (message.chat.type === 'private') {
      return trigger?.private?.enabled ?? false;
    }
    
    const groupTrigger = trigger?.group;
    if (!groupTrigger) return false;
    
    if (groupTrigger.at && message.raw.atUsers?.some(u => u.dingtalkId === this.robotCode)) {
      return true;
    }
    
    if (groupTrigger.prefix?.some(p => message.content.startsWith(p))) {
      return true;
    }
    
    if (groupTrigger.keyword?.some(k => message.content.includes(k))) {
      return true;
    }
    
    return false;
  }
}
```

**Step 2: 提交index.ts**

```bash
git add gateway/src/channels/dingtalk/index.ts
git commit -m "feat(dingtalk): implement DingtalkChannel with message normalization"
```

---

## Task 4: 实现卡片构建器和动作处理器

**Files:**
- Create: `gateway/src/channels/dingtalk/card-builder.ts`
- Create: `gateway/src/channels/dingtalk/card-actions.ts`

**Step 1: 创建card-builder.ts**

创建 `gateway/src/channels/dingtalk/card-builder.ts`:

```typescript
import { CardData } from './types.js';

export class CardBuilder {
  static buildAICard(content: string, flowStatus: number = 2): CardData {
    return {
      flowStatus,
      msgContent: content,
    };
  }

  static buildProcessingCard(): CardData {
    return {
      flowStatus: 1,
      msgContent: '正在处理中...',
    };
  }

  static buildStreamingCard(content: string): CardData {
    return {
      flowStatus: 2,
      msgContent: content,
    };
  }

  static buildFinishedCard(content: string): CardData {
    return {
      flowStatus: 3,
      msgContent: content,
    };
  }

  static buildErrorCard(error: string): CardData {
    return {
      flowStatus: 5,
      msgContent: `❌ 处理失败: ${error}`,
    };
  }
}
```

**Step 2: 创建card-actions.ts**

创建 `gateway/src/channels/dingtalk/card-actions.ts`:

```typescript
import { CardActionEvent } from './types.js';
import { DingtalkChannel } from './index.js';
import { logInfo, logError } from '../../utils/logger.js';

type CardActionHandlerFn = (event: CardActionEvent, channel: DingtalkChannel) => Promise<void>;

export class CardActionHandler {
  private channel: DingtalkChannel;
  private handlers: Map<string, CardActionHandlerFn> = new Map();

  constructor(channel: DingtalkChannel) {
    this.channel = channel;
    this.registerDefaultHandlers();
  }

  private registerDefaultHandlers(): void {
    this.register('help', this.handleHelp.bind(this));
    this.register('status', this.handleStatus.bind(this));
  }

  register(actionId: string, handler: CardActionHandlerFn): void {
    this.handlers.set(actionId, handler);
  }

  async handle(event: CardActionEvent): Promise<void> {
    logInfo('DingtalkCardAction', 'Handling card action', {
      actionId: event.actionId,
      outTrackId: event.outTrackId,
    });

    const handler = this.handlers.get(event.actionId);
    if (handler) {
      try {
        await handler(event, this.channel);
      } catch (error) {
        logError('DingtalkCardAction', 'Handler error', { 
          actionId: event.actionId, 
          error: String(error) 
        });
      }
    } else {
      logInfo('DingtalkCardAction', 'No handler for action', { 
        actionId: event.actionId 
      });
    }
  }

  private async handleHelp(event: CardActionEvent, channel: DingtalkChannel): Promise<void> {
    await channel.sendMessage(
      event.chat.id,
      event.chat.type,
      '🤖 帮助信息已发送到聊天窗口'
    );
  }

  private async handleStatus(event: CardActionEvent, channel: DingtalkChannel): Promise<void> {
    await channel.sendMessage(
      event.chat.id,
      event.chat.type,
      '✅ 系统运行正常'
    );
  }
}
```

**Step 3: 提交卡片相关文件**

```bash
git add gateway/src/channels/dingtalk/card-builder.ts gateway/src/channels/dingtalk/card-actions.ts
git commit -m "feat(dingtalk): add card builder and action handler"
```

---

## Task 5: 更新配置系统

**Files:**
- Modify: `gateway/src/config.ts`

**Step 1: 添加钉钉配置类型**

修改 `gateway/src/config.ts`，在现有接口后添加：

```typescript
// 在 FeishuChannelConfig 后添加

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

**Step 2: 更新Config接口**

修改 `gateway/src/config.ts`，更新Config接口：

```typescript
export interface Config {
  gateway: GatewayConfig;
  runner: RunnerConfig;
  channels: {
    'qq-official': QQOfficialChannelConfig;
    feishu?: FeishuChannelConfig;
    dingtalk?: DingtalkChannelConfig;
  };
  features?: FeaturesConfig;
}
```

**Step 3: 添加环境变量读取**

修改 `gateway/src/config.ts`，在loadConfig函数末尾添加：

```typescript
// 在 loadConfig 函数中，飞书配置读取后添加

// 从环境变量覆盖钉钉配置
const envDingtalkClientId = process.env.DINGTALK_CLIENT_ID;
const envDingtalkClientSecret = process.env.DINGTALK_CLIENT_SECRET;

if (envDingtalkClientId && config.channels.dingtalk) {
  config.channels.dingtalk.clientId = envDingtalkClientId;
}
if (envDingtalkClientSecret && config.channels.dingtalk) {
  config.channels.dingtalk.clientSecret = envDingtalkClientSecret;
}
```

**Step 4: 提交配置更新**

```bash
git add gateway/src/config.ts
git commit -m "feat(dingtalk): add config types and env variable support"
```

---

## Task 6: 集成到Router

**Files:**
- Modify: `gateway/src/core/router.ts`

**Step 1: 添加导入**

修改 `gateway/src/core/router.ts`，在文件顶部添加：

```typescript
import { DingtalkChannel } from '../channels/dingtalk/index.js';
import { CardActionHandler as DingtalkCardActionHandler } from '../channels/dingtalk/card-actions.js';
```

**Step 2: 添加变量声明**

在现有变量声明后添加：

```typescript
let dingtalkChannel: DingtalkChannel | null = null;
let dingtalkCardHandler: DingtalkCardActionHandler | null = null;
```

**Step 3: 添加初始化逻辑**

在 `initRouter` 函数中，飞书渠道初始化后添加：

```typescript
if (config.channels.dingtalk?.enabled) {
  dingtalkChannel = new DingtalkChannel(config.channels.dingtalk);
  dingtalkChannel.onMessage(async (msg) => {
    await handleMessage(msg, 'dingtalk');
  });
  dingtalkCardHandler = new DingtalkCardActionHandler(dingtalkChannel);
  dingtalkChannel.onCardAction(async (event) => {
    await dingtalkCardHandler!.handle(event);
  });
  await dingtalkChannel.connect();
  logInfo('Router', 'Dingtalk channel connected');
}
```

**Step 4: 更新handleMessage函数签名**

修改 `handleMessage` 函数，扩展platform类型：

```typescript
export async function handleMessage(message: any, platform: 'qq' | 'feishu' | 'dingtalk' = 'qq'): Promise<void> {
```

**Step 5: 更新sendResponse函数**

在 `sendResponse` 函数中添加钉钉处理：

```typescript
else if (platform === 'dingtalk' && dingtalkChannel) {
  const sentMsgId = await dingtalkChannel.sendMessage(
    message.chat.id,
    message.chat.type,
    response
  );
  
  if (sentMsgId) {
    logInfo('Router', 'Message sent successfully', { 
      platform,
      msg_id: sentMsgId,
      chat_type: message.chat.type 
    });
  }
  return sentMsgId;
}
```

**Step 6: 添加导出函数**

在文件末尾添加：

```typescript
export function getDingtalkChannel(): DingtalkChannel | null {
  return dingtalkChannel;
}
```

**Step 7: 提交Router集成**

```bash
git add gateway/src/core/router.ts
git commit -m "feat(dingtalk): integrate DingtalkChannel into Router"
```

---

## Task 7: 更新配置文件

**Files:**
- Modify: `config.yaml`
- Modify: `.env.example`

**Step 1: 更新config.yaml**

修改 `config.yaml`，在channels部分添加：

```yaml
channels:
  qq-official:
    enabled: true
    appId: ""
    appSecret: ""
    trigger:
      group:
        at: true
        keyword: ["/"]
      private:
        enabled: true
  feishu:
    enabled: true
    appId: ""
    appSecret: ""
    domain: "feishu"
    dailyReport:
      enabled: true
      targetUserId: ""
      schedule: "0 8 * * *"
      uploadToDrive: true
      driveFolderPath: "我的文件夹/AI日报"
      drivePermissionUserId: ""
  dingtalk:
    enabled: true
    clientId: ""
    clientSecret: ""
    robotCode: ""
    trigger:
      group:
        at: true
        keyword: []
        prefix: ["/"]
      private:
        enabled: true
    messageType: "markdown"
```

**Step 2: 更新.env.example**

修改 `.env.example`，添加钉钉配置：

```env
# 钉钉机器人
DINGTALK_CLIENT_ID=your_client_id_here
DINGTALK_CLIENT_SECRET=your_client_secret_here
```

**Step 3: 提交配置文件更新**

```bash
git add config.yaml .env.example
git commit -m "feat(dingtalk): add config.yaml and .env.example entries"
```

---

## Task 8: 编译和测试

**Step 1: 编译项目**

Run: `cd gateway && npm run build`

Expected: 编译成功，无错误

**Step 2: 检查类型错误**

Run: `cd gateway && npx tsc --noEmit`

Expected: 无类型错误

**Step 3: 提交最终版本**

```bash
git add -A
git commit -m "feat(dingtalk): complete Dingtalk channel integration"
```

---

## 验证清单

- [ ] 依赖安装成功
- [ ] TypeScript编译无错误
- [ ] 类型定义完整
- [ ] DingtalkClient连接正常
- [ ] DingtalkChannel消息标准化正确
- [ ] Router集成正确
- [ ] 配置文件格式正确
- [ ] 环境变量读取正常

## 测试建议

1. 在钉钉开发者后台创建企业内部应用
2. 配置机器人能力，选择Stream模式
3. 获取Client ID和Client Secret
4. 配置.env文件
5. 启动Gateway服务
6. 在钉钉中测试私聊和群聊@机器人
