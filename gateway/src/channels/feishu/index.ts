import { v4 as uuidv4 } from 'uuid';
import { FeishuClient } from './client.js';
import { FeishuConfig, FeishuMessageEvent, UnifiedMessage, CardCallbackEvent } from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

const HELP_TEXT = `🤖 ClawChat AI助手

可用指令：
/help - 显示帮助信息
/status - 查看系统状态
/daily - 手动触发日报

💡 提示：直接发送消息即可与我对话`;

export class FeishuChannel {
  private client: FeishuClient;
  private config: FeishuConfig;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;
  private cardActionHandler: ((event: CardCallbackEvent) => void) | null = null;
  private lastSentMessages: Map<string, { messageId: string; content: string; timestamp: number }> = new Map();

  constructor(config: FeishuConfig) {
    this.config = config;
    this.client = new FeishuClient(config);
  }

  async connect(): Promise<void> {
    await this.client.connect();
    this.client.on('message', (event: FeishuMessageEvent) => {
      logInfo('FeishuChannel', 'Event received in channel', {
        messageId: event.message_id,
        chatType: event.chat_type,
        msgType: event.msg_type,
      });
      const unified = this.normalize(event);
      if (this.messageHandler) {
        this.messageHandler(unified);
      }
    });
    this.client.on('card_action', (event: CardCallbackEvent) => {
      logInfo('FeishuChannel', 'Card action received in channel', {
        action_id: event.action.action_id,
        open_id: event.open_id,
      });
      if (this.cardActionHandler) {
        this.cardActionHandler(event);
      }
    });
    logInfo('FeishuChannel', 'Channel connected');
  }

  async disconnect(): Promise<void> {
    await this.client.disconnect();
    logInfo('FeishuChannel', 'Channel disconnected');
  }

  onMessage(handler: (msg: UnifiedMessage) => void): void {
    this.messageHandler = handler;
  }

  onCardAction(handler: (event: CardCallbackEvent) => void): void {
    this.cardActionHandler = handler;
  }

  async sendMessage(
    targetId: string, 
    targetType: 'private' | 'group', 
    content: string,
    replyTo?: string
  ): Promise<string | null> {
    if (content === '/help' || content === '/帮助') {
      content = HELP_TEXT;
    }

    try {
      let messageId: string | null;
      
      if (targetType === 'private') {
        messageId = await this.client.sendPrivateMessage(targetId, content, replyTo);
      } else {
        messageId = await this.client.sendGroupMessage(targetId, content, replyTo);
      }
      
      if (messageId) {
        this.lastSentMessages.set(targetId, {
          messageId,
          content,
          timestamp: Date.now()
        });
        
        this._cleanupOldMessages();
      }
      
      return messageId;
    } catch (error) {
      logError('FeishuChannel', 'Failed to send message', { 
        error: String(error),
        targetId,
        targetType 
      });
      return null;
    }
  }

  async sendMessageWithReference(
    targetId: string,
    targetType: 'private' | 'group',
    content: string,
    referenceMessageId?: string
  ): Promise<string | null> {
    return await this.sendMessage(targetId, targetType, content, referenceMessageId);
  }

  getLastSentMessage(targetId: string): { messageId: string; content: string; timestamp: number } | undefined {
    return this.lastSentMessages.get(targetId);
  }

  private _cleanupOldMessages(): void {
    const maxAge = 24 * 60 * 60 * 1000;
    const now = Date.now();
    
    for (const [key, value] of this.lastSentMessages.entries()) {
      if (now - value.timestamp > maxAge) {
        this.lastSentMessages.delete(key);
      }
    }
  }

  async sendRichText(
    targetId: string,
    targetType: 'private' | 'group',
    title: string,
    content: string
  ): Promise<string | null> {
    const receiveIdType = targetType === 'private' ? 'open_id' : 'chat_id';
    return await this.client.sendRichTextMessage(targetId, receiveIdType, title, content);
  }

  async sendDailyReport(
    targetId: string,
    targetType: 'private' | 'group',
    report: {
      date: string;
      title: string;
      ai_news: Array<{ title: string; summary: string; url?: string }>;
      hot_topics: Array<{ title: string; summary: string }>;
      summary: string;
      tips: string;
    }
  ): Promise<string | null> {
    const lines: string[] = [
      `📰 ${report.title}`,
      `📅 ${report.date}`,
      '',
      '━━━━━━━━━━━━━━━━━━━━',
      '',
      '🔥 AI热点资讯',
      '',
    ];

    for (let i = 0; i < Math.min(report.ai_news.length, 5); i++) {
      const item = report.ai_news[i];
      lines.push(`${i + 1}. ${item.title}`);
      if (item.summary) {
        lines.push(`   ${item.summary.substring(0, 100)}...`);
      }
      lines.push('');
    }

    lines.push('━━━━━━━━━━━━━━━━━━━━');
    lines.push('');
    lines.push('📈 今日热点话题');
    lines.push('');

    for (let i = 0; i < Math.min(report.hot_topics.length, 3); i++) {
      const item = report.hot_topics[i];
      lines.push(`${i + 1}. ${item.title}`);
      lines.push('');
    }

    lines.push('━━━━━━━━━━━━━━━━━━━━');
    lines.push('');
    lines.push(`📝 今日摘要: ${report.summary}`);
    lines.push('');
    lines.push(report.tips);
    lines.push('');
    lines.push('🤖 ClawChat AI助手 为您服务');

    const content = lines.join('\n');
    return await this.sendMessage(targetId, targetType, content);
  }

  async sendInteractiveCard(
    targetId: string,
    targetType: 'private' | 'group',
    cardContent: any
  ): Promise<string | null> {
    try {
      const receiveIdType = targetType === 'private' ? 'open_id' : 'chat_id';
      
      const response = await this.client.sendCardMessage(
        targetId,
        receiveIdType,
        cardContent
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

  private normalize(event: FeishuMessageEvent): UnifiedMessage {
    let content = '';
    try {
      const parsed = JSON.parse(event.content);
      content = parsed.text || event.content;
    } catch {
      content = event.content;
    }

    if (event.mentions) {
      for (const mention of event.mentions) {
        content = content.replace(mention.key, '').trim();
      }
    }

    return {
      id: event.message_id || uuidv4(),
      platform: 'feishu',
      type: 'text',
      sender: {
        id: event.sender.sender_id.open_id,
        name: event.sender.sender_id.open_id,
      },
      chat: {
        id: event.chat_type === 'p2p' ? event.sender.sender_id.open_id : event.chat_id,
        type: event.chat_type === 'p2p' ? 'private' : 'group',
      },
      content: content,
      raw: event,
      timestamp: parseInt(event.create_time),
    };
  }
}
