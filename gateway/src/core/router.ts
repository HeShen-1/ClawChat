import { RpcClient } from './rpc.js';
import { QQOfficialChannel } from '../channels/qq-official/index.js';
import { loadConfig } from '../config.js';

let rpcClient: RpcClient;
let qqChannel: QQOfficialChannel;

export async function initRouter(): Promise<void> {
  const config = loadConfig();
  
  rpcClient = new RpcClient(config.runner.host, config.runner.port);
  
  if (!config.channels['qq-official']?.enabled) {
    throw new Error('QQ Official channel is not enabled in config.yaml');
  }
  
  qqChannel = new QQOfficialChannel(config.channels['qq-official']);
  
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