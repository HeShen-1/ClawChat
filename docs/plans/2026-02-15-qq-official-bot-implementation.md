# QQ 官方机器人集成实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 实现 Gateway 集成 QQ 官方机器人，通过 WebSocket 接收消息并被动回复

**Architecture:** Gateway 通过 QQ 官方 WebSocket 网关连接，获取消息事件后转发给 Runner 处理，返回响应后被动回复

**Tech Stack:** Node.js, WebSocket, QQ Open Platform API

---

## Task 1: 配置凭证

**Files:**
- Modify: `config.yaml`

**Step 1: 添加 QQ 机器人配置**

修改 `config.yaml`:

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

---

## Task 2: 创建 QQ 官方机器人类型定义

**Files:**
- Create: `gateway/src/channels/qq-official/types.ts`

**Step 1: 创建类型文件**

```typescript
export interface QQOfficialConfig {
  appId: string;
  appSecret: string;
  trigger: {
    group: { at: boolean; keyword: string[] };
    private: { enabled: boolean };
  };
}

export interface GatewayEvent {
  op: number;
  d: any;
  s: number | null;
  t: string;
}

export interface MessageEvent {
  id: string;
  channel_id?: string;
  guild_id?: string;
  content: string;
  author: {
    id: string;
    username: string;
  };
  message_type: number;
  srcguild_id?: string;
}

export enum OpCode {
  Dispatch = 0,
  Heartbeat = 1,
  Identify = 2,
  Resume = 6,
  Reconnect = 7,
  InvalidSession = 9,
  Hello = 10,
  HeartbeatACK = 11,
}

export enum MessageType {
  Text = 0,
  Image = 1,
  Audio = 2,
  Video = 3,
  File = 4,
  Mixed = 10,
}
```

---

## Task 3: 创建 WebSocket 客户端

**Files:**
- Create: `gateway/src/channels/qq-official/client.ts`

**Step 1: 实现 WebSocket 客户端**

```typescript
import WebSocket from 'ws';
import { QQOfficialConfig, GatewayEvent, OpCode } from './types.js';

export class QQOfficialClient {
  private ws: WebSocket | null = null;
  private config: QQOfficialConfig;
  private messageHandler: ((event: any) => void) | null = null;
  private seq: number | null = null;
  private sessionId: string = '';
  private heartbeatInterval: NodeJS.Timeout | null = null;
  private token: string = '';

  constructor(config: QQOfficialConfig) {
    this.config = config;
  }

  async connect(): Promise<void> {
    await this.fetchToken();
    const gatewayUrl = await this.fetchGatewayUrl();
    this.connectWebSocket(gatewayUrl);
  }

  private async fetchToken(): Promise<void> {
    const response = await fetch('https://api.sgroup.qq.com/getAppAccessToken', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        appId: this.config.appId,
        clientSecret: this.config.appSecret,
      }),
    });
    const data = await response.json();
    this.token = data.access_token;
  }

  private async fetchGatewayUrl(): Promise<string> {
    const response = await fetch(
      `https://api.sgroup.qq.com/gateway?compress=0`,
      {
        headers: {
          'Authorization': `QQBot ${this.token}`,
        },
      }
    );
    const data = await response.json();
    return data.url;
  }

  private connectWebSocket(url: string): void {
    this.ws = new WebSocket(url, {
      headers: {
        'Authorization': `QQBot ${this.token}`,
      },
    });

    this.ws.on('open', () => {
      console.log('QQ Official Bot connected');
    });

    this.ws.on('message', (data) => {
      const event: GatewayEvent = JSON.parse(data.toString());
      this.handleEvent(event);
    });

    this.ws.on('error', (error) => {
      console.error('WebSocket error:', error);
    });

    this.ws.on('close', () => {
      console.log('WebSocket closed, reconnecting...');
      setTimeout(() => this.connect(), 5000);
    });
  }

  private handleEvent(event: GatewayEvent): void {
    switch (event.op) {
      case OpCode.Hello:
        console.log('Received Hello, starting heartbeat');
        this.startHeartbeat(event.d.heartbeat_interval);
        break;
      case OpCode.Dispatch:
        this.seq = event.s;
        if (event.t === 'READY' || event.t === 'RESUMED') {
          this.sessionId = event.d.session_id;
        }
        if (event.t === 'AT_MESSAGE' || event.t === 'C2C_MESSAGE_CREATE') {
          if (this.messageHandler) {
            this.messageHandler(event.d);
          }
        }
        break;
      case OpCode.HeartbeatACK:
        console.log('Heartbeat acknowledged');
        break;
    }
  }

  private startHeartbeat(interval: number): void {
    this.heartbeatInterval = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({
          op: OpCode.Heartbeat,
          d: this.seq,
        }));
      }
    }, interval);
  }

  onMessage(handler: (event: any) => void): void {
    this.messageHandler = handler;
  }

  async sendMessage(channelId: string, message: string): Promise<void> {
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/channels/${channelId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          msg_id: Date.now().toString(),
          content: message,
        }),
      }
    );
    if (!response.ok) {
      const error = await response.text();
      console.error('Failed to send message:', error);
    }
  }
}
```

---

## Task 4: 创建渠道适配器

**Files:**
- Create: `gateway/src/channels/qq-official/index.ts`

**Step 1: 实现消息处理**

```typescript
import { QQOfficialClient } from './client.js';
import { QQOfficialConfig, MessageEvent } from './types.js';
import { v4 as uuidv4 } from 'uuid';

export interface UnifiedMessage {
  id: string;
  platform: string;
  type: string;
  sender: {
    id: string;
    name: string;
    groupId?: string;
  };
  chat: {
    id: string;
    type: 'group' | 'private';
  };
  content: string;
  raw: any;
  timestamp: number;
}

export class QQOfficialChannel {
  private client: QQOfficialClient;
  private config: QQOfficialConfig;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;

  constructor(config: QQOfficialConfig) {
    this.config = config;
    this.client = new QQOfficialClient(config);
  }

  async connect(): Promise<void> {
    await this.client.connect();
    this.client.onMessage((event) => {
      const unified = this.normalize(event);
      if (this.shouldRespond(unified) && this.messageHandler) {
        this.messageHandler(unified);
      }
    });
  }

  onMessage(handler: (msg: UnifiedMessage) => void): void {
    this.messageHandler = handler;
  }

  async sendMessage(targetId: string, targetType: 'private' | 'group', content: string): Promise<void> {
    await this.client.sendMessage(targetId, content);
  }

  private normalize(event: MessageEvent): UnifiedMessage {
    const isGroup = !!event.guild_id;
    return {
      id: uuidv4(),
      platform: 'qq-official',
      type: 'text',
      sender: {
        id: event.author.id,
        name: event.author.username,
      },
      chat: {
        id: event.channel_id || event.guild_id || '',
        type: isGroup ? 'group' : 'private',
      },
      content: event.content,
      raw: event,
      timestamp: Date.now(),
    };
  }

  private shouldRespond(msg: UnifiedMessage): boolean {
    const trigger = this.config.trigger;
    
    if (msg.chat.type === 'private') {
      return trigger.private.enabled;
    }
    
    if (msg.chat.type === 'group') {
      const hasAt = msg.content.includes('[CQ:at,');
      const hasKeyword = trigger.group.keyword.some(k => msg.content.startsWith(k));
      return (trigger.group.at && hasAt) || hasKeyword;
    }
    
    return false;
  }
}
```

---

## Task 5: 注册渠道

**Files:**
- Modify: `gateway/src/index.ts`

**Step 1: 更新入口文件**

修改 `gateway/src/index.ts`:

```typescript
import { startWsServer } from './server/ws.js';
import { startHttpServer } from './server/http.js';
import { initRouter, handleMessage } from './core/router.js';
import { loadConfig } from './config.js';

async function main() {
  const config = loadConfig();
  
  await startWsServer(config.gateway.port);
  await startHttpServer(config.gateway.httpPort);
  
  await initRouter();
  
  console.log('Gateway started');
}

main().catch(console.error);
```

---

## Task 6: 测试

**Step 1: 启动 Gateway**

```bash
cd gateway && npm run dev
```

**Step 2: 确认连接成功**

日志应显示:
```
QQ Official Bot connected
```

**Step 3: 在沙箱群中 @机器人测试**
