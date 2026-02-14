import { RpcClient } from './rpc.js';
import { QQChannel } from '../channels/qq/index.js';
import { loadConfig } from '../config.js';

let rpcClient: RpcClient;
let qqChannel: QQChannel;

export async function initRouter(): Promise<void> {
  const config = loadConfig();
  
  rpcClient = new RpcClient(config.runner.host, config.runner.port);
  qqChannel = new QQChannel(config.channels.qq);
  
  qqChannel.onMessage(async (msg) => {
    await handleMessage(msg);
  });
  
  await qqChannel.connect();
}

export async function handleMessage(message: any): Promise<void> {
  try {
    const response = await rpcClient.sendMessage(message.content, []);
    
    await qqChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response
    );
  } catch (error) {
    console.error('Handle message error:', error);
  }
}