import { RpcClient } from './rpc.js';
import { QQOfficialChannel } from '../channels/qq-official/index.js';
import { loadConfig } from '../config.js';
import { logInfo, logError } from '../utils/logger.js';

let rpcClient: RpcClient;
let qqChannel: QQOfficialChannel;

export async function initRouter(): Promise<void> {
  const config = loadConfig();
  
  rpcClient = new RpcClient(config.runner.host, config.runner.port);
  await rpcClient.connect();
  logInfo('Router', 'RPC connected to Runner', { host: config.runner.host, port: config.runner.port });
  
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
    logInfo('Router', 'Processing message', { 
      chat_type: message.chat.type, 
      chat_id: message.chat.id,
      content_preview: message.content.substring(0, 50),
      msg_id: message.msgId
    });
    
    const chatId = message.chat.id;
    
    const response = await rpcClient.sendMessage(
      message.content, 
      [], 
      chatId,
      message.chat.type,
      message.platform
    );
    
    logInfo('Router', 'Sending response', { 
      chat_type: message.chat.type,
      chat_id: chatId,
      response_length: response.length
    });
    
    const sentMsgId = await qqChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response,
      message.msgId,
      message.eventId
    );
    
    if (sentMsgId) {
      logInfo('Router', 'Message sent successfully', { 
        msg_id: sentMsgId,
        chat_type: message.chat.type 
      });
    } else {
      logError('Router', 'Message sent but no msg_id returned', {
        chat_type: message.chat.type,
        chat_id: chatId
      });
    }
  } catch (error) {
    logError('Router', 'Handle message error', { 
      error: String(error),
      stack: (error as Error).stack,
      chat_type: message.chat.type,
      chat_id: message.chat.id
    });
  }
}