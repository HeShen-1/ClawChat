// gateway/src/index.ts
import { startWsServer } from './server/ws.js';
import { startHttpServer } from './server/http.js';
import { loadConfig } from './config.js';

async function main() {
  const config = loadConfig();
  
  await startWsServer(config.gateway.port);
  await startHttpServer(config.gateway.httpPort);
  
  console.log('Gateway started');
}

main().catch(console.error);
