import WebSocket from 'ws';
import axios from 'axios';
import { EventEmitter } from 'events';
import { 
  FeishuConfig, 
  FeishuEvent, 
  FeishuTokenResponse,
  FeishuMessageResponse,
  FeishuMessageEvent 
} from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

const FEISHU_API = 'https://open.feishu.cn/open-apis';
const LARK_API = 'https://open.larksuite.com/open-apis';

export class FeishuClient extends EventEmitter {
  private config: FeishuConfig;
  private tenantAccessToken: string = '';
  private tokenExpiry: number = 0;
  private ws?: WebSocket;
  private heartbeatInterval?: NodeJS.Timeout;
  private baseUrl: string;
  private wsUrl: string;

  constructor(config: FeishuConfig) {
    super();
    this.config = config;
    this.baseUrl = config.domain === 'lark' ? LARK_API : FEISHU_API;
    this.wsUrl = config.domain === 'lark' 
      ? 'wss://open.larksuite.com/open-apis/event/v2/bot/pull'
      : 'wss://open.feishu.cn/open-apis/event/v2/bot/pull';
  }

  async connect(): Promise<void> {
    await this.refreshTenantAccessToken();
    await this.startWebSocket();
    logInfo('FeishuClient', 'Connected to Feishu');
  }

  async disconnect(): Promise<void> {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
    }
    if (this.ws) {
      this.ws.close();
    }
    this.tenantAccessToken = '';
    logInfo('FeishuClient', 'Disconnected');
  }

  private async refreshTenantAccessToken(): Promise<void> {
    try {
      const response = await axios.post<FeishuTokenResponse>(
        `${this.baseUrl}/auth/v3/tenant_access_token/internal`,
        {
          app_id: this.config.appId,
          app_secret: this.config.appSecret,
        }
      );

      if (response.data.code !== 0) {
        throw new Error(`Failed to get token: ${response.data.msg}`);
      }

      this.tenantAccessToken = response.data.tenant_access_token;
      this.tokenExpiry = Date.now() + (response.data.expire - 300) * 1000;

      logInfo('FeishuClient', 'Token refreshed', { 
        expires_in: response.data.expire 
      });

      setTimeout(() => this.refreshTenantAccessToken(), response.data.expire * 1000 - 300000);
    } catch (error) {
      logError('FeishuClient', 'Failed to refresh token', { error: String(error) });
      throw error;
    }
  }

  private async startWebSocket(): Promise<void> {
    return new Promise((resolve, reject) => {
      logInfo('FeishuClient', 'Starting WebSocket connection...');

      this.ws = new WebSocket(this.wsUrl, {
        headers: {
          'Authorization': `Bearer ${this.tenantAccessToken}`,
        },
      });

      this.ws.on('open', () => {
        logInfo('FeishuClient', 'WebSocket connected');
        this.startHeartbeat();
        resolve();
      });

      this.ws.on('message', (data: Buffer) => {
        this.handleMessage(data);
      });

      this.ws.on('error', (error) => {
        logError('FeishuClient', 'WebSocket error', { error: String(error) });
        this.emit('error', error);
      });

      this.ws.on('close', () => {
        logInfo('FeishuClient', 'WebSocket closed, reconnecting...');
        setTimeout(() => this.startWebSocket(), 5000);
      });
    });
  }

  private startHeartbeat(): void {
    this.heartbeatInterval = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: 'heartbeat' }));
      }
    }, 30000);
  }

  private handleMessage(data: Buffer): void {
    try {
      const event = JSON.parse(data.toString()) as FeishuEvent;
      
      if (event.type === 'event_callback' && event.event) {
        const messageEvent = event.event as FeishuMessageEvent;
        if (messageEvent.msg_type === 'text') {
          this.emit('message', messageEvent);
        }
      }
    } catch (error) {
      logError('FeishuClient', 'Failed to parse message', { error: String(error) });
    }
  }

  async sendPrivateMessage(openId: string, content: string): Promise<string | null> {
    try {
      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=open_id`,
        {
          receive_id: openId,
          msg_type: 'text',
          content: JSON.stringify({ text: content }),
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send message', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Private message sent', { 
        openId, 
        messageId: response.data.data?.message_id 
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send private message', { error: String(error) });
      return null;
    }
  }

  async sendGroupMessage(chatId: string, content: string): Promise<string | null> {
    try {
      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=chat_id`,
        {
          receive_id: chatId,
          msg_type: 'text',
          content: JSON.stringify({ text: content }),
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send group message', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Group message sent', { 
        chatId, 
        messageId: response.data.data?.message_id 
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send group message', { error: String(error) });
      return null;
    }
  }

  async sendRichTextMessage(
    receiveId: string, 
    receiveIdType: 'open_id' | 'chat_id', 
    title: string, 
    content: string
  ): Promise<string | null> {
    try {
      const richContent = [
        [
          { tag: 'text', text: content }
        ]
      ];

      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=${receiveIdType}`,
        {
          receive_id: receiveId,
          msg_type: 'post',
          content: JSON.stringify({
            zh_cn: {
              title: title,
              content: richContent,
            },
          }),
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send rich text', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Rich text message sent', { 
        receiveId, 
        messageId: response.data.data?.message_id 
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send rich text message', { error: String(error) });
      return null;
    }
  }

  async sendCardMessage(
    receiveId: string,
    receiveIdType: 'open_id' | 'chat_id',
    title: string,
    elements: any[]
  ): Promise<string | null> {
    try {
      const card = {
        type: 'template',
        data: {
          template_id: 'AAqkqwKJp',
          template_variable: {
            title: title,
            elements: elements
          }
        }
      };

      const response = await axios.post<FeishuMessageResponse>(
        `${this.baseUrl}/im/v1/messages?receive_id_type=${receiveIdType}`,
        {
          receive_id: receiveId,
          msg_type: 'interactive',
          content: JSON.stringify(card),
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send card', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send card message', { error: String(error) });
      return null;
    }
  }
}
