import http, { IncomingMessage, ServerResponse } from 'http';
import { CardCallbackHandler } from '../channels/feishu/card-callback.js';
import { logInfo, logError } from '../utils/logger.js';

let cardCallbackHandler: CardCallbackHandler | null = null;

export function setCardCallbackHandler(handler: CardCallbackHandler): void {
  cardCallbackHandler = handler;
}

export async function startHttpServer(port: number): Promise<void> {
  const server = http.createServer(async (req: IncomingMessage, res: ServerResponse) => {
    const url = req.url || '/';
    
    if (url === '/health') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ status: 'ok' }));
      return;
    }
    
    if (url === '/feishu/callback' && req.method === 'POST') {
      await handleFeishuCallback(req, res);
      return;
    }
    
    res.writeHead(404);
    res.end('Not Found');
  });
  
  return new Promise((resolve, reject) => {
    server.on('error', (err: NodeJS.ErrnoException) => {
      if (err.code === 'EADDRINUSE') {
        console.error(`Port ${port} is already in use. Trying ${port + 1}...`);
        server.listen(port + 1, () => {
          console.log(`HTTP server running on port ${port + 1}`);
          resolve();
        });
      } else {
        reject(err);
      }
    });
    
    server.listen(port, () => {
      console.log(`HTTP server running on port ${port}`);
      resolve();
    });
  });
}

async function handleFeishuCallback(req: IncomingMessage, res: ServerResponse): Promise<void> {
  try {
    const body = await readRequestBody(req);
    
    logInfo('HTTP', 'Feishu callback received', {
      content_length: body.length
    });
    
    const parsedBody = JSON.parse(body);
    
    if (parsedBody.type === 'url_verification') {
      const challenge = parsedBody.challenge || '';
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ challenge }));
      logInfo('HTTP', 'URL verification completed', { challenge });
      return;
    }
    
    if (!cardCallbackHandler) {
      logError('HTTP', 'Card callback handler not initialized');
      res.writeHead(500, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ code: -1, msg: 'Handler not initialized' }));
      return;
    }
    
    const result = await cardCallbackHandler.handleCallback(parsedBody);
    
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(result));
    
  } catch (error) {
    logError('HTTP', 'Error handling feishu callback', { error: String(error) });
    res.writeHead(500, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ code: -1, msg: 'Internal server error' }));
  }
}

function readRequestBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', (chunk) => {
      body += chunk.toString();
    });
    req.on('end', () => {
      resolve(body);
    });
    req.on('error', (error) => {
      reject(error);
    });
  });
}
