import WebSocket from 'ws';

export interface OneBotMessage {
  post_type: string;
  message_type: string;
  sub_type?: string;
  user_id?: number;
  group_id?: number;
  message?: string;
  raw_message?: string;
  message_id?: number;
  self_id?: number;
}

export interface QQConfig {
  wsEndpoint?: string;
}

export class QQClient {
  private ws: WebSocket | null = null;
  private config: QQConfig;
  private messageHandler: ((msg: OneBotMessage) => void) | null = null;
  private selfId: number = 0;
  private connected: boolean = false;

  constructor(config: QQConfig) {
    this.config = config;
  }

  getSelfId(): number {
    return this.selfId;
  }

  async connect(): Promise<void> {
    if (!this.config.wsEndpoint) {
      this.connected = true;
      return;
    }
    
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.config.wsEndpoint);
      
      this.ws.on('open', () => {
        console.log('QQ client connected');
        this.connected = true;
        resolve();
      });
      
      this.ws.on('message', (data) => {
        try {
          const msg = JSON.parse(data.toString()) as OneBotMessage;
          
          if (msg.post_type === 'meta_event' && msg.meta_event_type === 'lifecycle') {
            this.selfId = msg.self_id || 0;
            console.log(`Robot QQ ID: ${this.selfId}`);
          }
          
          if (msg.post_type === 'message' && this.messageHandler) {
            this.messageHandler(msg);
          }
        } catch (error) {
          console.error('Parse error:', error);
        }
      });
      
      this.ws.on('error', reject);
    });
  }

  onMessage(handler: (msg: OneBotMessage) => void): void {
    this.messageHandler = handler;
  }

  async sendPrivateMessage(userId: number, message: string): Promise<void> {
    await this.send('send_private_msg', { user_id: userId, message });
  }

  async sendGroupMessage(groupId: number, message: string): Promise<void> {
    await this.send('send_group_msg', { group_id: groupId, message });
  }

  private async send(action: string, params: Record<string, unknown>): Promise<void> {
    if (!this.connected || !this.ws) {
      throw new Error('Not connected to QQ');
    }
    
    const payload = { action, params, echo: Date.now().toString() };
    this.ws.send(JSON.stringify(payload));
  }
}
