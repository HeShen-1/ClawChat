import { WebSocketServer, WebSocket } from 'ws';

interface Client {
  ws: WebSocket;
  id: string;
}

const clients = new Map<string, Client>();

export async function startWsServer(port: number): Promise<void> {
  const wss = new WebSocketServer({ port, host: '0.0.0.0' });
  
  wss.on('connection', (ws, req) => {
    const clientId = `client_${Date.now()}`;
    clients.set(clientId, { ws, id: clientId });
    
    console.log(`NapCat connected: ${req.socket.remoteAddress}`);
    
    ws.on('message', (data) => {
      try {
        const message = JSON.parse(data.toString());
        console.log('Received:', message);
      } catch (error) {
        console.error('Message error:', error);
      }
    });
    
    ws.on('close', () => {
      clients.delete(clientId);
    });
  });
  
  console.log(`WebSocket server running on port ${port}`);
}

export function sendToClient(clientId: string, data: unknown): void {
  const client = clients.get(clientId);
  if (client?.ws.readyState === WebSocket.OPEN) {
    client.ws.send(JSON.stringify(data));
  }
}