import WebSocket from 'ws';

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
      console.log(`[RpcClient] Connected to Runner at ${this.host}:${this.port}`);
      resolve();
    });
    
    this.ws.on('error', (error) => {
      this.isConnected = false;
      if (this.reconnectAttempts < this.maxReconnectAttempts) {
        this.reconnectAttempts++;
        const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
        console.log(`[RpcClient] Connection failed, retrying in ${delay}ms (attempt ${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
        setTimeout(() => this.doConnect(resolve, reject), delay);
      } else {
        reject(new Error(`Failed to connect after ${this.maxReconnectAttempts} attempts: ${error.message}`));
      }
    });
    
    this.ws.on('close', () => {
      this.isConnected = false;
      console.log('[RpcClient] Connection closed, attempting to reconnect...');
      this.scheduleReconnect();
    });
  }

  private scheduleReconnect(): void {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
      setTimeout(() => {
        this.connect().catch(err => {
          console.error('[RpcClient] Reconnect failed:', err.message);
        });
      }, delay);
    }
  }

  async sendMessage(
    content: string, 
    context: string[], 
    chatId?: string,
    chatType?: 'private' | 'group',
    platform?: string
  ): Promise<string> {
    if (!this.ws || !this.isConnected) {
      throw new Error('Not connected to Runner');
    }

    return new Promise((resolve, reject) => {
      const request = {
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
}