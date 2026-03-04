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
