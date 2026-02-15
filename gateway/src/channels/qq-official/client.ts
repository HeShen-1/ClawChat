import WebSocket from 'ws';
import { QQOfficialConfig, GatewayEvent, OpCode } from './types.js';

export class QQOfficialClient {
  private ws: WebSocket | null = null;
  private config: QQOfficialConfig;
  private messageHandler: ((event: any) => void) | null = null;
  private seq: number | null = null;
  private sessionId: string = '';
  private heartbeatInterval: NodeJS.Timeout | null = null;
  private token: string = '';
  private intents: number = 0;
  private tokenRefreshTimer: NodeJS.Timeout | null = null;
  private tokenExpiresAt: number = 0;

  constructor(config: QQOfficialConfig) {
    this.config = config;
    this.intents = (1 << 25) | (1 << 30);
  }

  async connect(): Promise<void> {
    await this.fetchToken();
    const gatewayUrl = await this.fetchGatewayUrl();
    this.connectWebSocket(gatewayUrl);
  }

  private async fetchToken(): Promise<void> {
    const response = await fetch('https://bots.qq.com/app/getAppAccessToken', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        appId: this.config.appId,
        clientSecret: this.config.appSecret,
      }),
    });
    const data = await response.json();
    if (data.access_token) {
      this.token = data.access_token;
      const expiresIn = data.expires_in || 3600;
      this.tokenExpiresAt = Date.now() + (expiresIn - 300) * 1000;
      console.log('Token fetched successfully, expires in:', expiresIn, 'seconds');
      
      this.scheduleTokenRefresh(expiresIn - 300);
    } else {
      throw new Error(`Failed to fetch token: ${JSON.stringify(data)}`);
    }
  }

  private scheduleTokenRefresh(secondsUntilRefresh: number): void {
    if (this.tokenRefreshTimer) {
      clearTimeout(this.tokenRefreshTimer);
    }
    
    const refreshMs = Math.max(secondsUntilRefresh * 1000, 60000);
    
    this.tokenRefreshTimer = setTimeout(async () => {
      console.log('Token refresh: refreshing token...');
      try {
        await this.fetchToken();
        console.log('Token refreshed successfully');
      } catch (error) {
        console.error('Token refresh failed:', error);
        setTimeout(() => this.scheduleTokenRefresh(60), 60000);
      }
    }, refreshMs);
    
    console.log(`Token refresh scheduled in ${Math.round(refreshMs / 1000 / 60)} minutes`);
  }

  private async ensureTokenValid(): Promise<void> {
    if (Date.now() >= this.tokenExpiresAt) {
      console.log('Token expired, refreshing...');
      await this.fetchToken();
    }
  }

  private async fetchGatewayUrl(): Promise<string> {
    const response = await fetch(
      `https://api.sgroup.qq.com/gateway?compress=0`,
      {
        headers: {
          'Authorization': `QQBot ${this.token}`,
        },
      }
    );
    const data = await response.json();
    if (data.url) {
      return data.url;
    }
    throw new Error(`Failed to fetch gateway: ${JSON.stringify(data)}`);
  }

  private connectWebSocket(url: string): void {
    this.ws = new WebSocket(url, {
      headers: {
        'Authorization': `QQBot ${this.token}`,
      },
    });

    this.ws.on('open', () => {
      console.log('QQ Official Bot WebSocket connected');
    });

    this.ws.on('message', (data) => {
      const event: GatewayEvent = JSON.parse(data.toString());
      this.handleEvent(event);
    });

    this.ws.on('error', (error) => {
      console.error('WebSocket error:', error);
    });

    this.ws.on('close', () => {
      console.log('WebSocket closed, reconnecting in 5 seconds...');
      if (this.heartbeatInterval) {
        clearInterval(this.heartbeatInterval);
      }
      setTimeout(async () => {
        try {
          await this.fetchToken();
          const gatewayUrl = await this.fetchGatewayUrl();
          this.connectWebSocket(gatewayUrl);
        } catch (error) {
          console.error('Reconnect failed:', error);
        }
      }, 5000);
    });
  }

  private handleEvent(event: GatewayEvent): void {
    switch (event.op) {
      case OpCode.Hello:
        console.log('Received Hello, starting heartbeat');
        this.startHeartbeat(event.d.heartbeat_interval);
        break;
      case OpCode.Dispatch:
        this.seq = event.s ?? null;
        if (event.t === 'READY' || event.t === 'RESUMED') {
          this.sessionId = event.d.session_id;
          console.log(`Session ID: ${this.sessionId}`);
        }
        if (event.t === 'AT_MESSAGE' || event.t === 'C2C_MESSAGE_CREATE') {
          if (this.messageHandler) {
            this.messageHandler(event.d);
          }
        }
        break;
      case OpCode.HeartbeatACK:
        console.log('Heartbeat acknowledged');
        break;
      case OpCode.Reconnect:
        console.log('Reconnect requested');
        break;
      case OpCode.InvalidSession:
        console.log('Invalid session');
        break;
    }
  }

  private startHeartbeat(interval: number): void {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
    }
    
    const heartbeatMs = interval;
    
    this.heartbeatInterval = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({
          op: OpCode.Heartbeat,
          d: this.seq,
        }));
      }
    }, heartbeatMs);
  }

  onMessage(handler: (event: any) => void): void {
    this.messageHandler = handler;
  }

  async sendMessage(channelId: string, message: string, msgId?: string): Promise<void> {
    await this.ensureTokenValid();
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/channels/${channelId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          msg_id: msgId || Date.now().toString(),
          content: message,
        }),
      }
    );
    if (!response.ok) {
      const error = await response.text();
      console.error('Failed to send message:', error);
      throw new Error(`Failed to send message: ${error}`);
    }
  }

  async sendPrivateMessage(userId: string, message: string): Promise<void> {
    await this.ensureTokenValid();
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/users/${userId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          content: message,
        }),
      }
    );
    if (!response.ok) {
      const error = await response.text();
      console.error('Failed to send private message:', error);
      throw new Error(`Failed to send private message: ${error}`);
    }
  }
}
