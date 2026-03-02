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
