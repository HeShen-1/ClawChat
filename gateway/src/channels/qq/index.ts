import { QQClient, OneBotMessage } from './client.js';
import { UnifiedMessage } from './types.js';
import { v4 as uuidv4 } from 'uuid';

export interface QQChannelConfig {
  wsEndpoint?: string;
  trigger: {
    group: { at: boolean; keyword: string[] };
    private: { enabled: boolean };
  };
}

export class QQChannel {
  private client: QQClient;
  private config: QQChannelConfig;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;

  constructor(config: QQChannelConfig) {
    this.config = config;
    this.client = new QQClient({ wsEndpoint: config.wsEndpoint });
  }

  async connect(): Promise<void> {
    if (this.config.wsEndpoint) {
      await this.client.connect();
    }
    this.client.onMessage((msg) => {
      const unified = this.normalize(msg);
      if (this.shouldRespond(unified) && this.messageHandler) {
        this.messageHandler(unified);
      }
    });
  }

  onMessage(handler: (msg: UnifiedMessage) => void): void {
    this.messageHandler = handler;
  }

  async sendMessage(targetId: string, targetType: 'private' | 'group', content: string): Promise<void> {
    const id = parseInt(targetId);
    if (targetType === 'private') {
      await this.client.sendPrivateMessage(id, content);
    } else {
      await this.client.sendGroupMessage(id, content);
    }
  }

  private normalize(msg: OneBotMessage): UnifiedMessage {
    const isGroup = msg.message_type === 'group';
    const id = isGroup ? msg.group_id!.toString() : msg.user_id!.toString();
    
    return {
      id: uuidv4(),
      platform: 'qq',
      type: 'text',
      sender: {
        id: msg.user_id!.toString(),
        name: `User_${msg.user_id}`,
        groupId: isGroup ? msg.group_id!.toString() : undefined,
      },
      chat: {
        id,
        type: isGroup ? 'group' : 'private',
      },
      content: msg.message || msg.raw_message || '',
      raw: msg,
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