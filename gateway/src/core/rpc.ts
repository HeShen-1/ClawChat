import WebSocket from 'ws';
import { logInfo, logError, logDebug } from '../utils/logger.js';

export class RpcClient {
  private ws: WebSocket | null = null;
  private host: string;
  private port: number;
  private reconnectAttempts: number = 0;
  private maxReconnectAttempts: number = 10;
  private reconnectDelay: number = 1000;
  private isConnected: boolean = false;

  constructor(host: string, port: number) {
    this.host = host;
    this.port = port;
  }

  async connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.doConnect(resolve, reject);
    });
  }

  private doConnect(resolve: () => void, reject: (error: Error) => void): void {
    this.ws = new WebSocket(`ws://${this.host}:${this.port}`);
    
    this.ws.on('open', () => {
      this.isConnected = true;
      this.reconnectAttempts = 0;
      logInfo('RpcClient', 'Connected to Runner', { host: this.host, port: this.port });
      resolve();
    });
    
    this.ws.on('error', (error) => {
      this.isConnected = false;
      if (this.reconnectAttempts < this.maxReconnectAttempts) {
        this.reconnectAttempts++;
        const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
        logInfo('RpcClient', 'Connection failed, retrying', { 
          delay, 
          attempt: this.reconnectAttempts, 
          maxAttempts: this.maxReconnectAttempts 
        });
        setTimeout(() => this.doConnect(resolve, reject), delay);
      } else {
        reject(new Error(`Failed to connect after ${this.maxReconnectAttempts} attempts: ${error.message}`));
      }
    });
    
    this.ws.on('close', () => {
      this.isConnected = false;
      logInfo('RpcClient', 'Connection closed, attempting to reconnect');
      this.scheduleReconnect();
    });
  }

  private scheduleReconnect(): void {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
      setTimeout(() => {
        this.connect().catch(err => {
          logError('RpcClient', 'Reconnect failed', { error: err.message });
        });
      }, delay);
    }
  }

  async sendMessage(
    content: string, 
    context: string[], 
    chatId?: string,
    chatType?: 'private' | 'group',
    platform?: string,
    sender?: { id: string; name: string; unionId?: string; staffId?: string }
  ): Promise<string> {
    if (!this.ws || !this.isConnected) {
      throw new Error('Not connected to Runner');
    }

    return new Promise((resolve, reject) => {
      const request: any = {
        jsonrpc: '2.0',
        method: 'sendMessage',
        params: { 
          content, 
          context, 
          chat_id: chatId || 'default',
          chat_type: chatType || 'private',
          platform: platform || 'qq'
        },
        id: Date.now().toString()
      };
      
      if (sender) {
        request.params.sender = sender;
      }

      this.ws!.send(JSON.stringify(request));
      
      let response = '';
      const handler = (data: Buffer) => {
        response += data.toString();
        try {
          const result = JSON.parse(response);
          resolve(result.result.content);
        } catch {
        }
      };
      
      this.ws!.once('message', handler);
      
      setTimeout(() => reject(new Error('Timeout')), 120000);
    });
  }

  async *sendMessageStream(
    content: string, 
    context: string[], 
    chatId?: string,
    chatType?: 'private' | 'group',
    platform?: string,
    sender?: { id: string; name: string; unionId?: string; staffId?: string }
  ): AsyncGenerator<string, void, unknown> {
    if (!this.ws || !this.isConnected) {
      throw new Error('Not connected to Runner');
    }

    const requestId = Date.now().toString();
    const request: any = {
      jsonrpc: '2.0',
      method: 'sendMessage',
      params: { 
        content, 
        context, 
        chat_id: chatId || 'default',
        chat_type: chatType || 'private',
        platform: platform || 'qq',
        stream: true
      },
      id: requestId
    };
    
    if (sender) {
      request.params.sender = sender;
    }

    logDebug('RpcClient', 'Sending stream request', { requestId, content_preview: content.substring(0, 50) });
    this.ws.send(JSON.stringify(request));

    const pendingChunks: string[] = [];
    let done = false;
    let error: string | null = null;

    const messageHandler = (data: Buffer) => {
      try {
        const result = JSON.parse(data.toString());
        
        if (result.id && result.id !== requestId) {
          return;
        }
        
        if (result.result?.type === 'done') {
          done = true;
          logDebug('RpcClient', 'Stream done', { requestId });
        } else if (result.result?.type === 'chunk') {
          pendingChunks.push(result.result.content);
        } else if (result.error) {
          error = result.error.message || String(result.error);
          done = true;
          logError('RpcClient', 'Stream error', { requestId, error });
        } else if (result.result?.content) {
          pendingChunks.push(result.result.content);
        }
      } catch (e) {
        logError('RpcClient', 'Parse error', { error: String(e), data: data.toString().substring(0, 100) });
      }
    };

    this.ws.on('message', messageHandler);

    try {
      while (!done) {
        while (pendingChunks.length > 0) {
          const chunk = pendingChunks.shift()!;
          if (chunk) yield chunk;
        }
        
        if (!done) {
          await new Promise(resolve => setTimeout(resolve, 50));
        }
      }
      
      while (pendingChunks.length > 0) {
        const chunk = pendingChunks.shift()!;
        if (chunk) yield chunk;
      }
      
      if (error) {
        yield `Error: ${error}`;
      }
      
      logDebug('RpcClient', 'Stream completed', { requestId });
    } finally {
      this.ws.off('message', messageHandler);
    }
  }
}