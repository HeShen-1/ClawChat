import WebSocket from 'ws';
import { QQOfficialConfig, GatewayEvent, OpCode } from './types.js';
import { logInfo, logError, logWarn, logDebug } from '../../utils/logger.js';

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
    this.intents = (1 << 25) | (1 << 26);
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
      logInfo('QQBot', 'Token fetched', { expires_in_seconds: expiresIn });
      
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
      logInfo('QQBot', 'Token refresh: refreshing token');
      try {
        await this.fetchToken();
        logInfo('QQBot', 'Token refreshed successfully');
      } catch (error) {
        logError('QQBot', 'Token refresh failed', { error: String(error) });
        setTimeout(() => this.scheduleTokenRefresh(60), 60000);
      }
    }, refreshMs);
    
    logInfo('QQBot', 'Token refresh scheduled', { minutes: Math.round(refreshMs / 1000 / 60) });
  }

  private async ensureTokenValid(): Promise<void> {
    if (Date.now() >= this.tokenExpiresAt) {
      logWarn('QQBot', 'Token expired, refreshing');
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
      logInfo('QQBot', 'WebSocket connected');
    });

    this.ws.on('message', (data) => {
      const event: GatewayEvent = JSON.parse(data.toString());
      this.handleEvent(event);
    });

    this.ws.on('error', (error) => {
      logError('QQBot', 'WebSocket error', { error: String(error) });
    });

    this.ws.on('close', () => {
      logWarn('QQBot', 'WebSocket closed, reconnecting in 5 seconds');
      if (this.heartbeatInterval) {
        clearInterval(this.heartbeatInterval);
      }
      setTimeout(async () => {
        try {
          await this.fetchToken();
          const gatewayUrl = await this.fetchGatewayUrl();
          this.connectWebSocket(gatewayUrl);
        } catch (error) {
          logError('QQBot', 'Reconnect failed', { error: String(error) });
        }
      }, 5000);
    });
  }

  private handleEvent(event: GatewayEvent): void {
    switch (event.op) {
      case OpCode.Hello:
        logInfo('QQBot', 'Received Hello, starting heartbeat', { interval_ms: event.d.heartbeat_interval });
        this.startHeartbeat(event.d.heartbeat_interval);
        this.sendIdentify();
        break;
      case OpCode.Dispatch:
        this.seq = event.s ?? null;
        if (event.t === 'READY' || event.t === 'RESUMED') {
          this.sessionId = event.d.session_id;
          logInfo('QQBot', 'Session established', { session_id: this.sessionId, event_type: event.t });
        }
        if (event.t === 'GROUP_AT_MESSAGE_CREATE' || event.t === 'C2C_MESSAGE_CREATE' || 
            event.t === 'DIRECT_MESSAGE_CREATE' || event.t === 'AT_MESSAGE_CREATE' ||
            event.t === 'MESSAGE_CREATE') {
          if (this.messageHandler) {
            logInfo('QQBot', 'Message received', { event_type: event.t, msg_id: event.d?.id });
            this.messageHandler(event.d);
          }
        }
        break;
      case OpCode.HeartbeatACK:
        logDebug('QQBot', 'Heartbeat acknowledged');
        break;
      case OpCode.Reconnect:
        logWarn('QQBot', 'Reconnect requested by server');
        break;
      case OpCode.InvalidSession:
        logError('QQBot', 'Invalid session');
        break;
    }
  }

  private sendIdentify(): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
    
    this.ws.send(JSON.stringify({
      op: OpCode.Identify,
      d: {
        token: `QQBot ${this.token}`,
        intents: this.intents,
        properties: {
          $os: 'clawchat',
          $browser: 'clawchat-gateway',
          $device: 'clawchat-gateway',
        },
      },
    }));
    logInfo('QQBot', 'Identify sent', { intents: this.intents });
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

  async sendGroupMessage(groupOpenid: string, message: string, msgId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    const body: any = {
      content: message,
      msg_type: 0,
    };
    
    if (msgId) body.msg_id = msgId;
    
    logInfo('QQBot', 'Sending group message', { group_openid: groupOpenid, msg_id: msgId });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/groups/${groupOpenid}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send group message', { 
        status: response.status, 
        error: error,
        group_openid: groupOpenid 
      });
      throw new Error(`Failed to send group message: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Group message sent', { msg_id: data.id });
    return data.id || null;
  }

  async sendMessage(channelId: string, message: string, msgId?: string, eventId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    const body: any = {
      content: message,
    };
    
    if (msgId) body.msg_id = msgId;
    if (eventId) body.event_id = eventId;
    
    logInfo('QQBot', 'Sending channel message', { channel_id: channelId, msg_id: msgId });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/channels/${channelId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send channel message', { 
        status: response.status, 
        error: error,
        channel_id: channelId 
      });
      throw new Error(`Failed to send message: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Channel message sent', { msg_id: data.id });
    return data.id || null;
  }

  async sendPrivateMessage(userId: string, message: string, msgId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    const body: any = {
      content: message,
      msg_type: 0,
    };
    
    if (msgId) body.msg_id = msgId;
    
    logInfo('QQBot', 'Sending private message', { user_id: userId, msg_id: msgId });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/users/${userId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send private message', { 
        status: response.status, 
        error: error,
        user_id: userId 
      });
      throw new Error(`Failed to send private message: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Private message sent', { msg_id: data.id });
    return data.id || null;
  }

  async sendGroupImage(groupOpenid: string, imagePath: string, msgId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    
    const fileInfo = await this.uploadMedia(imagePath, groupOpenid, 'group');
    if (!fileInfo) {
      throw new Error('Failed to upload image');
    }
    
    const body: any = {
      msg_type: 7,
      content: '',
      media: {
        file_info: fileInfo,
      },
    };
    
    if (msgId) body.msg_id = msgId;
    
    logInfo('QQBot', 'Sending group image', { group_openid: groupOpenid });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/groups/${groupOpenid}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send group image', { status: response.status, error });
      throw new Error(`Failed to send group image: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Group image sent', { msg_id: data.id });
    return data.id || null;
  }

  async sendPrivateImage(userId: string, imagePath: string, msgId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    
    const fileInfo = await this.uploadMedia(imagePath, userId, 'private');
    if (!fileInfo) {
      throw new Error('Failed to upload image');
    }
    
    const body: any = {
      msg_type: 7,
      content: '',
      media: {
        file_info: fileInfo,
      },
    };
    
    if (msgId) body.msg_id = msgId;
    
    logInfo('QQBot', 'Sending private image', { user_id: userId });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/users/${userId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send private image', { status: response.status, error });
      throw new Error(`Failed to send private image: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Private image sent', { msg_id: data.id });
    return data.id || null;
  }

  async sendGroupFile(groupOpenid: string, filePath: string, msgId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    
    const fileInfo = await this.uploadMedia(filePath, groupOpenid, 'group');
    if (!fileInfo) {
      throw new Error('Failed to upload file');
    }
    
    const body: any = {
      msg_type: 7,
      content: '',
      media: {
        file_info: fileInfo,
      },
    };
    
    if (msgId) body.msg_id = msgId;
    
    logInfo('QQBot', 'Sending group file', { group_openid: groupOpenid });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/groups/${groupOpenid}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send group file', { status: response.status, error });
      throw new Error(`Failed to send group file: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Group file sent', { msg_id: data.id });
    return data.id || null;
  }

  async sendPrivateFile(userId: string, filePath: string, msgId?: string): Promise<string | null> {
    await this.ensureTokenValid();
    
    const fileInfo = await this.uploadMedia(filePath, userId, 'private');
    if (!fileInfo) {
      throw new Error('Failed to upload file');
    }
    
    const body: any = {
      msg_type: 7,
      content: '',
      media: {
        file_info: fileInfo,
      },
    };
    
    if (msgId) body.msg_id = msgId;
    
    logInfo('QQBot', 'Sending private file', { user_id: userId });
    
    const response = await fetch(
      `https://api.sgroup.qq.com/v2/users/${userId}/messages`,
      {
        method: 'POST',
        headers: {
          'Authorization': `QQBot ${this.token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }
    );
    
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to send private file', { status: response.status, error });
      throw new Error(`Failed to send private file: ${error}`);
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Private file sent', { msg_id: data.id });
    return data.id || null;
  }

  private async uploadMedia(filePath: string, targetId: string, targetType: 'group' | 'private'): Promise<string | null> {
    const fs = await import('fs');
    const path = await import('path');
    
    if (!fs.existsSync(filePath)) {
      logError('QQBot', 'File not found', { file_path: filePath });
      return null;
    }
    
    const fileData = fs.readFileSync(filePath);
    const fileName = path.basename(filePath);
    const ext = path.extname(filePath).toLowerCase().slice(1);
    
    let fileType = 1;
    if (['png', 'jpg', 'jpeg', 'gif', 'bmp'].includes(ext)) {
      fileType = 1;
    } else {
      fileType = 2;
    }
    
    const url = targetType === 'group'
      ? `https://api.sgroup.qq.com/v2/groups/${targetId}/files`
      : `https://api.sgroup.qq.com/v2/users/${targetId}/files`;
    
    const boundary = `----ClawChatBoundary${Date.now()}`;
    const fileMimeType = this._getMimeType(ext);
    
    const payload: Buffer[] = [];
    
    payload.push(Buffer.from(`--${boundary}\r\n`));
    payload.push(Buffer.from(`Content-Disposition: form-data; name="file"; filename="${fileName}"\r\n`));
    payload.push(Buffer.from(`Content-Type: ${fileMimeType}\r\n\r\n`));
    payload.push(fileData);
    payload.push(Buffer.from(`\r\n--${boundary}\r\n`));
    payload.push(Buffer.from(`Content-Disposition: form-data; name="file_type"\r\n\r\n`));
    payload.push(Buffer.from(String(fileType)));
    payload.push(Buffer.from(`\r\n--${boundary}--\r\n`));
    
    const body = Buffer.concat(payload);
    
    logInfo('QQBot', 'Uploading media', { file_name: fileName, file_type: fileType, target_type: targetType, size: fileData.length });
    
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Authorization': `QQBot ${this.token}`,
        'Content-Type': `multipart/form-data; boundary=${boundary}`,
      },
      body: body,
    });
    
    if (!response.ok) {
      const error = await response.text();
      logError('QQBot', 'Failed to upload media', { status: response.status, error });
      return null;
    }
    
    const data = await response.json();
    logInfo('QQBot', 'Media uploaded', { file_info: data.file_info });
    return data.file_info || null;
  }
  
  private _getMimeType(ext: string): string {
    const mimeTypes: Record<string, string> = {
      'png': 'image/png',
      'jpg': 'image/jpeg',
      'jpeg': 'image/jpeg',
      'gif': 'image/gif',
      'bmp': 'image/bmp',
      'webp': 'image/webp',
      'pdf': 'application/pdf',
      'zip': 'application/zip',
      'gz': 'application/gzip',
      'tar': 'application/x-tar',
    };
    return mimeTypes[ext] || 'application/octet-stream';
  }
}
