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
      behaviors: [
        {
          type: 'callback',
          value: {
            action_id: action.action_id,
            ...action.value || {}
          }
        }
      ]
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
