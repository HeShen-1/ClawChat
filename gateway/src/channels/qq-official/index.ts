import { v4 as uuidv4 } from 'uuid';
import { QQOfficialClient } from './client.js';
import { QQOfficialConfig, MessageEvent } from './types.js';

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
    if (targetType === 'private') {
      await this.client.sendPrivateMessage(targetId, content);
    } else {
      await this.client.sendMessage(targetId, content);
    }
  }

  private normalize(event: MessageEvent): UnifiedMessage {
    const isGroup = !!event.guild_id;
    return {
      id: event.id || uuidv4(),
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
      const hasAt = msg.content.includes('<@!');
      const hasKeyword = trigger.group.keyword.some(k => msg.content.startsWith(k));
      return (trigger.group.at && hasAt) || hasKeyword;
    }
    
    return false;
  }
}
