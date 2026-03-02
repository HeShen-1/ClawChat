import { startWsServer } from './server/ws.js';
import { startHttpServer, setCardCallbackHandler } from './server/http.js';
import { loadConfig } from './config.js';
import { initRouter, getFeishuChannel } from './core/router.js';
import { CardCallbackHandler } from './channels/feishu/card-callback.js';

async function main() {
  const config = loadConfig();
  
  await startWsServer(config.gateway.port);
  await startHttpServer(config.gateway.httpPort);
  await initRouter();
  
  // HTTP回调处理器（用于飞书开放平台配置的HTTP回调）
  const feishuChannel = getFeishuChannel();
  if (feishuChannel) {
    const cardCallbackHandler = new CardCallbackHandler(feishuChannel);
    setCardCallbackHandler(cardCallbackHandler);
    console.log('Card callback handler initialized');
  }
  
  console.log('Gateway started');
}

main().catch(console.error);
