import { WebSocketServer, WebSocket } from 'ws';

interface Client {
  ws: WebSocket;
  id: string;
}

const clients = new Map<string, Client>();

function startWss(port: number, host: string = '0.0.0.0'): WebSocketServer {
  return new WebSocketServer({ port, host });
}

export async function startWsServer(port: number): Promise<number> {
  let actualPort = port;
  let wss: WebSocketServer | null = null;
  
  while (actualPort < port + 10) {
    try {
      wss = startWss(actualPort);
      break;
    } catch (err: any) {
      if (err.code === 'EADDRINUSE') {
        console.log(`Port ${actualPort} in use, trying ${actualPort + 1}...`);
        actualPort++;
      } else {
        throw err;
      }
    }
  }
  
  if (!wss) {
    throw new Error(`Could not find available port in range ${port}-${port + 9}`);
  }
  
  wss.on('connection', (ws, req) => {
    const clientId = `client_${Date.now()}`;
    clients.set(clientId, { ws, id: clientId });
    
    console.log(`Client connected: ${req.socket.remoteAddress}`);
    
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
  
  console.log(`WebSocket server running on port ${actualPort}`);
  return actualPort;
}

export function sendToClient(clientId: string, data: unknown): void {
  const client = clients.get(clientId);
  if (client?.ws.readyState === WebSocket.OPEN) {
    client.ws.send(JSON.stringify(data));
  }
}