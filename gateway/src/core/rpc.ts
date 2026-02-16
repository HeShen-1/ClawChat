import WebSocket from 'ws';

export class RpcClient {
  private ws: WebSocket | null = null;
  private host: string;
  private port: number;

  constructor(host: string, port: number) {
    this.host = host;
    this.port = port;
  }

  async connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(`ws://${this.host}:${this.port}`);
      
      this.ws.on('open', resolve);
      this.ws.on('error', reject);
    });
  }

  async sendMessage(content: string, context: string[], chatId?: string): Promise<string> {
    if (!this.ws) throw new Error('Not connected');

    return new Promise((resolve, reject) => {
      const request = {
        jsonrpc: '2.0',
        method: 'sendMessage',
        params: { content, context, chat_id: chatId || 'default' },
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