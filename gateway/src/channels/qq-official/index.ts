import { v4 as uuidv4 } from 'uuid';
import { QQOfficialClient } from './client.js';
import { QQOfficialConfig, MessageEvent } from './types.js';

export interface UnifiedMessage {
  id: string;
  eventId?: string;
  msgId?: string;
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

  async sendMessage(targetId: string, targetType: 'private' | 'group', content: string, msgId?: string, eventId?: string): Promise<string | null> {
    if (targetType === 'private') {
      return await this.client.sendPrivateMessage(targetId, content, msgId);
    } else {
      return await this.client.sendGroupMessage(targetId, content, msgId);
    }
  }

  async sendFile(targetId: string, targetType: 'private' | 'group', filePath: string, msgId?: string, eventId?: string): Promise<string | null> {
    if (targetType === 'private') {
      return await this.client.sendPrivateFile(targetId, filePath, msgId);
    } else {
      return await this.client.sendGroupFile(targetId, filePath, msgId);
    }
  }

  async sendImage(targetId: string, targetType: 'private' | 'group', imagePath: string, msgId?: string, eventId?: string): Promise<string | null> {
    if (targetType === 'private') {
      return await this.client.sendPrivateImage(targetId, imagePath, msgId);
    } else {
      return await this.client.sendGroupImage(targetId, imagePath, msgId);
    }
  }

  private normalize(event: MessageEvent): UnifiedMessage {
    let chatType: 'group' | 'private' = 'private';
    let chatId = '';
    
    if (event.group_openid) {
      chatType = 'group';
      chatId = event.group_openid;
    } else if (event.author.user_openid) {
      chatType = 'private';
      chatId = event.author.user_openid;
    } else if (event.guild_id) {
      chatType = 'private';
      chatId = event.guild_id;
    } else if (event.channel_id) {
      chatType = 'private';
      chatId = event.channel_id;
    }
    
    let content = event.content || '';
    content = content.replace(/<@!\d+>/g, '').trim();
    
    return {
      id: event.id || uuidv4(),
      eventId: event.event_id,
      msgId: event.id,
      platform: 'qq-official',
      type: 'text',
      sender: {
        id: event.author.member_openid || event.author.user_openid || event.author.id,
        name: event.author.username || 'User',
      },
      chat: {
        id: chatId,
        type: chatType,
      },
      content: content,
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
      const rawContent = msg.raw?.content || '';
      const hasAt = rawContent.includes('<@!');
      const hasKeyword = trigger.group.keyword.some(k => msg.content.startsWith(k));
      return (trigger.group.at && hasAt) || hasKeyword;
    }
    
    return false;
  }
}
