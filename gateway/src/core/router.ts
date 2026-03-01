import { RpcClient } from './rpc.js';
import { QQOfficialChannel } from '../channels/qq-official/index.js';
import { FeishuChannel } from '../channels/feishu/index.js';
import { loadConfig } from '../config.js';
import { logInfo, logError } from '../utils/logger.js';
import { agentRouter, AgentType } from './agentRouter.js';

let rpcClient: RpcClient;
let qqChannel: QQOfficialChannel;
let feishuChannel: FeishuChannel | null = null;
let streamEnabled: boolean = false;
let multiAgentRoutingEnabled: boolean = false;
let initialized: boolean = false;

export async function initRouter(): Promise<void> {
  if (initialized) {
    logInfo('Router', 'Router already initialized, skipping');
    return;
  }
  
  const config = loadConfig();
  
  streamEnabled = config.features?.streamOutput ?? false;
  multiAgentRoutingEnabled = config.features?.multiAgentRouting ?? false;
  
  rpcClient = new RpcClient(config.runner.host, config.runner.port);
  await rpcClient.connect();
  logInfo('Router', 'RPC connected to Runner', { host: config.runner.host, port: config.runner.port, streamEnabled, multiAgentRoutingEnabled });
  
  if (!config.channels['qq-official']?.enabled && !config.channels.feishu?.enabled) {
    throw new Error('No channel is enabled in config.yaml');
  }
  
  if (config.channels['qq-official']?.enabled) {
    qqChannel = new QQOfficialChannel(config.channels['qq-official']);
    qqChannel.onMessage(async (msg) => {
      await handleMessage(msg, 'qq');
    });
    await qqChannel.connect();
    logInfo('Router', 'QQ Official channel connected');
  }
  
  if (config.channels.feishu?.enabled) {
    feishuChannel = new FeishuChannel(config.channels.feishu);
    feishuChannel.onMessage(async (msg) => {
      await handleMessage(msg, 'feishu');
    });
    await feishuChannel.connect();
    logInfo('Router', 'Feishu channel connected');
  }
  
  initialized = true;
}

export async function handleMessage(message: any, platform: 'qq' | 'feishu' = 'qq'): Promise<void> {
  try {
    logInfo('Router', 'Processing message', { 
      platform,
      chat_type: message.chat.type, 
      chat_id: message.chat.id,
      content_preview: message.content.substring(0, 50),
      msg_id: message.id
    });
    
    const chatId = message.chat.id;
    
    if (multiAgentRoutingEnabled) {
      const routeResult = agentRouter.routeByPlatform({
        content: message.content,
        platform,
        chatType: message.chat.type,
        chatId,
        timestamp: Date.now()
      });
      
      logInfo('Router', 'Agent routing result', {
        agentType: routeResult.agentType,
        confidence: routeResult.confidence,
        metadata: routeResult.metadata
      });
    }
    
    if (streamEnabled) {
      await handleStreamingMessage(message, platform, chatId);
    } else {
      const response = await rpcClient.sendMessage(
        message.content, 
        [], 
        chatId,
        message.chat.type,
        message.platform
      );
      
      logInfo('Router', 'Sending response', { 
        platform,
        chat_type: message.chat.type,
        chat_id: chatId,
        response_length: response.length
      });
      
      await sendResponse(platform, message, response);
    }
  } catch (error) {
    logError('Router', 'Handle message error', { 
      platform,
      error: String(error),
      stack: (error as Error).stack,
      chat_type: message.chat.type,
      chat_id: message.chat.id
    });
  }
}

async function handleStreamingMessage(message: any, platform: 'qq' | 'feishu', chatId: string): Promise<void> {
  let fullResponse = '';
  let lastSentContent = '';
  let lastSentMsgId: string | null = null;
  const minChunkSize = platform === 'qq' ? 100 : 200;
  const updateInterval = platform === 'qq' ? 1500 : 2000;
  let lastUpdateTime = Date.now();
  let chunkCount = 0;
  let isCommandResponse = false;
  let commandResponseSent = false;
  
  try {
    for await (const chunk of rpcClient.sendMessageStream(
      message.content,
      [],
      chatId,
      message.chat.type,
      message.platform
    )) {
      if (!chunk) continue;
      fullResponse += chunk;
      chunkCount++;
      
      if (chunkCount === 1 && fullResponse.length < 500 && !fullResponse.includes('\n\n')) {
        isCommandResponse = true;
      }
      
      const now = Date.now();
      const shouldUpdate = fullResponse.length - lastSentContent.length >= minChunkSize || now - lastUpdateTime >= updateInterval;
      
      if (!isCommandResponse && shouldUpdate) {
        lastSentMsgId = await sendResponse(platform, message, fullResponse, lastSentMsgId);
        lastSentContent = fullResponse;
        lastUpdateTime = now;
      }
    }
    
    if (isCommandResponse) {
      if (!commandResponseSent && fullResponse) {
        await sendResponse(platform, message, fullResponse, null);
        commandResponseSent = true;
        lastSentContent = fullResponse;
      }
    } else if (fullResponse && fullResponse !== lastSentContent) {
      await sendResponse(platform, message, fullResponse, platform === 'qq' ? lastSentMsgId : null);
    }
    
    logInfo('Router', 'Streaming response completed', { 
      platform,
      chat_type: message.chat.type,
      chat_id: chatId,
      response_length: fullResponse.length,
      chunk_count: chunkCount,
      is_command: isCommandResponse
    });
    
  } catch (error) {
    logError('Router', 'Streaming message error', { 
      platform,
      error: String(error),
      chat_id: chatId
    });
    
    if (fullResponse && fullResponse !== lastSentContent) {
      await sendResponse(platform, message, fullResponse, null);
    }
  }
}

async function sendResponse(platform: 'qq' | 'feishu', message: any, response: string, _lastMsgId?: string | null): Promise<string | null> {
  const config = loadConfig();
  const messageReferenceEnabled = config.features?.messageReference ?? false;
  
  if (platform === 'qq') {
    const sentMsgId = await qqChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response,
      message.msgId,
      message.eventId
    );
    
    if (sentMsgId) {
      logInfo('Router', 'Message sent successfully', { 
        platform,
        msg_id: sentMsgId,
        chat_type: message.chat.type 
      });
    }
    return sentMsgId;
  } else if (platform === 'feishu' && feishuChannel) {
    let replyTo: string | undefined;
    
    if (messageReferenceEnabled && message.id) {
      replyTo = message.id;
    }
    
    const sentMsgId = await feishuChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response,
      replyTo
    );
    
    if (sentMsgId) {
      logInfo('Router', 'Message sent successfully', { 
        platform,
        msg_id: sentMsgId,
        chat_type: message.chat.type,
        has_reference: !!replyTo
      });
    }
    return sentMsgId;
  }
  return null;
}

export function getFeishuChannel(): FeishuChannel | null {
  return feishuChannel;
}

export function getRpcClient(): RpcClient {
  return rpcClient;
}

export function isStreamEnabled(): boolean {
  return streamEnabled;
}

export function isMultiAgentRoutingEnabled(): boolean {
  return multiAgentRoutingEnabled;
}

export function getAgentRoutingStats(): Record<AgentType, number> {
  return agentRouter.getRoutingStats();
}
