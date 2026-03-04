import { v4 as uuidv4 } from 'uuid';
import { DingtalkClient } from './client.js';
import { 
  DingtalkChannelConfig, 
  DingtalkMessageEvent, 
  UnifiedMessage, 
  CardActionEvent 
} from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

export class DingtalkChannel {
  private client: DingtalkClient;
  private config: DingtalkChannelConfig;
  private messageHandler: ((msg: UnifiedMessage) => void) | null = null;
  private cardActionHandler: ((event: CardActionEvent) => void) | null = null;
  private robotCode: string;

  constructor(config: DingtalkChannelConfig) {
    this.config = config;
    this.robotCode = config.robotCode || config.clientId;
    logInfo('DingtalkChannel', 'Channel initialized', {
      robotCode: this.robotCode,
      clientId: config.clientId,
      trigger: config.trigger
    });
    this.client = new DingtalkClient(config);
  }

  async connect(): Promise<void> {
    await this.client.connect();
    this.client.on('message', (event: DingtalkMessageEvent) => {
      const unified = this.normalize(event);
      if (this.shouldRespond(unified)) {
        if (this.messageHandler) {
          this.messageHandler(unified);
        }
      }
    });
    this.client.on('card_action', (event: CardActionEvent) => {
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
    flowStatus: number = 2,
    fallbackImmediately: boolean = false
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

    if (result) {
      return outTrackId;
    } else {
      logInfo('DingtalkChannel', 'Card failed, will fallback to text message', { targetId, targetType });
      if (fallbackImmediately) {
        await this.sendMessage(targetId, targetType, content);
      }
      return null;
    }
  }

  async updateCardMessage(
    outTrackId: string,
    content: string,
    flowStatus: number = 2,
    isFinalize: boolean = false
  ): Promise<boolean> {
    if (!outTrackId) {
      return false;
    }
    
    const cardData = {
      flowStatus,
      msgContent: content,
    };

    const success = await this.client.updateCard(outTrackId, cardData, isFinalize);
    
    if (!success) {
      logInfo('DingtalkChannel', 'Update card failed, skipping update', { outTrackId });
    }
    
    return success;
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

    const isPrivate = event.conversationType === '1';
    const chatId = isPrivate 
      ? (event.senderStaffId || event.senderId) 
      : event.conversationId;

    logInfo('DingtalkChannel', 'Normalized', {
      type: isPrivate ? 'private' : 'group',
      chatId: chatId,
      sender: event.senderNick
    });

    return {
      id: event.msgId || uuidv4(),
      platform: 'dingtalk',
      type: 'text',
      sender: {
        id: event.senderId,
        name: event.senderNick || event.senderId,
        unionId: event.senderUnionId,
        staffId: event.senderStaffId,
      },
      chat: {
        id: chatId || 'default',
        type: isPrivate ? 'private' : 'group',
      },
      content: content,
      timestamp: event.createTime,
      raw: event,
    };
  }

  private shouldRespond(message: UnifiedMessage): boolean {
    const chatbotUserId = message.raw.chatbotUserId;
    const senderId = message.sender.id;
    const senderStaffId = message.raw.senderStaffId;
    
    if (chatbotUserId && (senderId === chatbotUserId || senderStaffId === chatbotUserId)) {
      logInfo('DingtalkChannel', 'Skipping self-sent message', {
        chatbotUserId,
        senderId,
        senderStaffId
      });
      return false;
    }
    
    const trigger = this.config.trigger;
    
    if (message.chat.type === 'private') {
      return trigger?.private?.enabled ?? false;
    }
    
    const groupTrigger = trigger?.group;
    if (!groupTrigger) {
      return false;
    }
    
    const atUsers = message.raw.atUsers || [];
    const robotCode = this.robotCode;
    
    if (groupTrigger.at && atUsers.length > 0) {
      const isAtRobot = atUsers.some(u => {
        return u.dingtalkId === robotCode || 
               u.staffId === robotCode || 
               u.dingtalkId === chatbotUserId;
      });
      if (isAtRobot) {
        return true;
      }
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
