import { v4 as uuidv4 } from 'uuid';
import { RpcClient } from './rpc.js';
import { QQOfficialChannel } from '../channels/qq-official/index.js';
import { FeishuChannel } from '../channels/feishu/index.js';
import { DingtalkChannel } from '../channels/dingtalk/index.js';
import { loadConfig } from '../config.js';
import { logInfo, logError, logDebug } from '../utils/logger.js';
import { agentRouter, AgentType } from './agentRouter.js';
import { CardBuilder } from '../channels/feishu/card-builder.js';
import { CardActionHandler } from '../channels/feishu/card-actions.js';
import { CardActionHandler as DingtalkCardActionHandler } from '../channels/dingtalk/card-actions.js';

let rpcClient: RpcClient;
let qqChannel: QQOfficialChannel;
let feishuChannel: FeishuChannel | null = null;
let dingtalkChannel: DingtalkChannel | null = null;
let cardActionHandler: CardActionHandler | null = null;
let dingtalkCardHandler: DingtalkCardActionHandler | null = null;
let streamEnabled: boolean = false;
let multiAgentRoutingEnabled: boolean = false;
let initialized: boolean = false;

const processingMessages = new Map<string, { timestamp: number, promise: Promise<void> }>();
const MESSAGE_DEDUP_TTL = 30000;
const recentMessageIds = new Map<string, number>();
const MESSAGE_ID_DEDUP_TTL = 120000;
const recentMessageContents = new Map<string, { timestamp: number, chatId: string }>();
const CONTENT_DEDUP_TTL = 120000;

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
  
  if (!config.channels['qq-official']?.enabled && !config.channels.feishu?.enabled && !config.channels.dingtalk?.enabled) {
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
    
    cardActionHandler = new CardActionHandler(feishuChannel);
    feishuChannel.onCardAction(async (event) => {
      await cardActionHandler!.handle(event);
    });
    
    await feishuChannel.connect();
    logInfo('Router', 'Feishu channel connected');
  }
  
  if (config.channels.dingtalk?.enabled) {
    dingtalkChannel = new DingtalkChannel(config.channels.dingtalk);
    dingtalkChannel.onMessage(async (msg) => {
      await handleMessage(msg, 'dingtalk');
    });
    dingtalkCardHandler = new DingtalkCardActionHandler(dingtalkChannel);
    dingtalkChannel.onCardAction(async (event) => {
      await dingtalkCardHandler!.handle(event);
    });
    await dingtalkChannel.connect();
    logInfo('Router', 'Dingtalk channel connected');
  }
  
  initialized = true;
}

export async function handleMessage(message: any, platform: 'qq' | 'feishu' | 'dingtalk' = 'qq'): Promise<void> {
  const now = Date.now();
  const senderId = message.sender?.id || 'unknown';
  
  const msgId = message.id || message.raw?.msgId || message.raw?.messageId || '';
  const messageIdKey = `${platform}:${message.chat.id}:${msgId}`;
  
  if (msgId && recentMessageIds.has(messageIdKey)) {
    logDebug('Router', 'Duplicate message ID detected, skipping', { 
      messageIdKey, 
      chatId: message.chat.id 
    });
    return;
  }
  
  const contentHash = `${platform}:${message.chat.id}:${senderId}:${message.content?.substring(0, 100) || ''}`;
  
  const recentContent = recentMessageContents.get(contentHash);
  if (recentContent && now - recentContent.timestamp < CONTENT_DEDUP_TTL) {
    logDebug('Router', 'Duplicate content detected, skipping', { 
      contentHash, 
      currentChatId: message.chat.id,
      previousChatId: recentContent.chatId 
    });
    return;
  }
  
  const processingKey = `${platform}:${message.chat.id}:${senderId}:${msgId || now.toString(36)}`;
  
  const existing = processingMessages.get(processingKey);
  if (existing && now - existing.timestamp < MESSAGE_DEDUP_TTL) {
    logDebug('Router', 'Message already processing, skipping', { processingKey });
    return;
  }
  
  if (msgId) {
    recentMessageIds.set(messageIdKey, now);
    setTimeout(() => recentMessageIds.delete(messageIdKey), MESSAGE_ID_DEDUP_TTL);
  }
  
  recentMessageContents.set(contentHash, { timestamp: now, chatId: message.chat.id });
  setTimeout(() => recentMessageContents.delete(contentHash), CONTENT_DEDUP_TTL);
  
  const promise = handleMessageInternal(message, platform);
  processingMessages.set(processingKey, { timestamp: now, promise });
  
  try {
    await promise;
  } finally {
    setTimeout(() => processingMessages.delete(processingKey), MESSAGE_DEDUP_TTL);
  }
}

async function handleMessageInternal(message: any, platform: 'qq' | 'feishu' | 'dingtalk'): Promise<void> {
  try {
    const contentPreview = message.content.substring(0, 30).replace(/\n/g, ' ');
    logInfo('Router', 'Message received', { 
      platform,
      type: message.chat.type, 
      content: contentPreview
    });
    
    const chatId = message.chat.id;
    const content = message.content.trim();
    
    if (platform === 'feishu' && feishuChannel) {
      if (content === '/help' || content === '/帮助' || content === '/' || content === '/menu') {
        await sendGuideCard(message);
        return;
      }
    }
    
    if (multiAgentRoutingEnabled) {
      const routeResult = agentRouter.routeByPlatform({
        content: message.content,
        platform,
        chatType: message.chat.type,
        chatId,
        timestamp: Date.now()
      });
      
      logInfo('Router', 'Routed', { agent: routeResult.agentType, confidence: routeResult.confidence });
    }
    
    const sender = message.sender ? {
      id: message.sender.id,
      name: message.sender.name,
      unionId: message.sender.unionId,
      staffId: message.sender.staffId
    } : undefined;
    
    if (streamEnabled) {
      await handleStreamingMessage(message, platform, chatId, sender);
    } else {
      const response = await rpcClient.sendMessage(
        message.content, 
        [], 
        chatId,
        message.chat.type,
        message.platform,
        sender
      );
      
      await sendResponse(platform, message, response);
    }
  } catch (error) {
    logError('Router', 'Handle message error', { 
      platform,
      error: String(error)
    });
  }
}

async function sendGuideCard(message: any): Promise<void> {
  if (!feishuChannel) return;
  
  const card = CardBuilder.buildGuideCard({
    type: 'guide',
    title: '🤖 ClawChat AI助手',
    content: '请选择您需要的功能类型：',
    actions: [],
    metadata: { original_query: message.content }
  });
  
  await feishuChannel.sendInteractiveCard(
    message.chat.id,
    message.chat.type,
    card
  );
  
  logInfo('Router', 'Guide card sent', { chat_id: message.chat.id });
}

async function sendResponseWithCard(message: any, response: string): Promise<void> {
  if (!feishuChannel) return;
  
  // 直接发送普通文本消息，不再自动添加卡片
  await sendResponse('feishu', message, response);
}

async function handleStreamingMessage(message: any, platform: 'qq' | 'feishu' | 'dingtalk', chatId: string, sender?: { id: string; name: string; unionId?: string; staffId?: string }): Promise<void> {
  let fullResponse = '';
  let lastSentContent = '';
  let lastSentMsgId: string | null = null;
  const minChunkSize = platform === 'qq' ? 100 : 150;
  const updateInterval = platform === 'qq' ? 1500 : 1000;
  let lastUpdateTime = Date.now();
  let chunkCount = 0;
  let isCommandResponse = false;
  let commandResponseSent = false;
  let firstChunkTime = 0;
  let dingtalkOutTrackId: string | null = null;
  let dingtalkCardAvailable = true;
  let finalMessageSent = false;
  let dingtalkFallbackToText = false;
  
  try {
    for await (const chunk of rpcClient.sendMessageStream(
      message.content,
      [],
      chatId,
      message.chat.type,
      message.platform,
      sender
    )) {
      if (!chunk) continue;
      
      if (chunkCount === 0) {
        firstChunkTime = Date.now();
      }
      
      fullResponse += chunk;
      chunkCount++;
      
      if (chunkCount <= 3) {
        const hasMultipleParagraphs = fullResponse.includes('\n\n');
        const hasCodeBlock = fullResponse.includes('```');
        const isShort = fullResponse.length < 400;
        const hasCommandPattern = /^[^a-zA-Z]*[\/／]/.test(message.content.trim());
        isCommandResponse = isShort && !hasMultipleParagraphs && !hasCodeBlock && hasCommandPattern;
      }
      
      if (isCommandResponse && !commandResponseSent) {
        const timeSinceFirstChunk = Date.now() - firstChunkTime;
        if (timeSinceFirstChunk > 200 || fullResponse.length > 300) {
          if (platform === 'dingtalk' && dingtalkChannel && dingtalkCardAvailable && !dingtalkFallbackToText) {
            const cardId = await dingtalkChannel.sendCardMessage(
              message.chat.id,
              message.chat.type,
              fullResponse,
              1
            );
            if (cardId) {
              dingtalkOutTrackId = cardId;
              finalMessageSent = true;
            } else {
              dingtalkCardAvailable = false;
              dingtalkFallbackToText = true;
            }
          } else if (platform !== 'dingtalk') {
            await sendResponse(platform, message, fullResponse, null);
            finalMessageSent = true;
          }
          lastSentContent = fullResponse;
          commandResponseSent = true;
        }
      }
      
      const now = Date.now();
      const shouldUpdate = fullResponse.length - lastSentContent.length >= minChunkSize || now - lastUpdateTime >= updateInterval;
      
      if (!isCommandResponse && shouldUpdate && !dingtalkFallbackToText) {
        if (platform === 'dingtalk' && dingtalkChannel && dingtalkCardAvailable) {
          if (!dingtalkOutTrackId) {
            const cardId = await dingtalkChannel.sendCardMessage(
              message.chat.id,
              message.chat.type,
              fullResponse,
              1
            );
            if (cardId) {
              dingtalkOutTrackId = cardId;
            } else {
              dingtalkCardAvailable = false;
              dingtalkFallbackToText = true;
            }
          } else {
            const updateSuccess = await dingtalkChannel.updateCardMessage(
              dingtalkOutTrackId,
              fullResponse,
              1,
              false
            );
            if (!updateSuccess) {
              dingtalkCardAvailable = false;
              dingtalkFallbackToText = true;
            }
          }
          lastSentContent = fullResponse;
          lastUpdateTime = now;
        } else if (platform !== 'dingtalk') {
          lastSentMsgId = await sendResponse(platform, message, fullResponse, lastSentMsgId);
          lastSentContent = fullResponse;
          lastUpdateTime = now;
        }
      }
    }
    
    if (isCommandResponse && !commandResponseSent && fullResponse) {
      if (platform === 'dingtalk' && dingtalkChannel && dingtalkCardAvailable && !dingtalkFallbackToText) {
        const cardId = await dingtalkChannel.sendCardMessage(
          message.chat.id,
          message.chat.type,
          fullResponse,
          2
        );
        if (cardId) {
          dingtalkOutTrackId = cardId;
          finalMessageSent = true;
        } else {
          dingtalkCardAvailable = false;
          dingtalkFallbackToText = true;
        }
      } else if (platform !== 'dingtalk') {
        await sendResponse(platform, message, fullResponse, null);
        finalMessageSent = true;
      }
      lastSentContent = fullResponse;
    } else if (!isCommandResponse && fullResponse && fullResponse !== lastSentContent && !dingtalkFallbackToText) {
      if (platform === 'dingtalk' && dingtalkChannel && dingtalkOutTrackId && dingtalkCardAvailable) {
        const updateSuccess = await dingtalkChannel.updateCardMessage(
          dingtalkOutTrackId,
          fullResponse,
          2,
          true
        );
        if (!updateSuccess) {
          dingtalkCardAvailable = false;
          dingtalkFallbackToText = true;
        } else {
          finalMessageSent = true;
        }
      } else if (platform !== 'dingtalk') {
        await sendResponse(platform, message, fullResponse, platform === 'qq' ? lastSentMsgId : null);
        finalMessageSent = true;
      }
    }
    
    if (!finalMessageSent && fullResponse) {
      if (platform === 'dingtalk' && dingtalkChannel) {
        await sendResponse(platform, message, fullResponse, null);
        finalMessageSent = true;
      }
    }
    
    logInfo('Router', 'Response sent', { 
      platform,
      type: message.chat.type,
      length: fullResponse.length,
      chunks: chunkCount,
      isCommand: isCommandResponse,
      dingtalkFallback: dingtalkFallbackToText
    });
    
  } catch (error) {
    logError('Router', 'Streaming error', { 
      platform,
      error: String(error)
    });
    
    if (!finalMessageSent && fullResponse && fullResponse !== lastSentContent) {
      await sendResponse(platform, message, fullResponse, null);
    }
  }
}

async function sendResponse(platform: 'qq' | 'feishu' | 'dingtalk', message: any, response: string, _lastMsgId?: string | null): Promise<string | null> {
  const config = loadConfig();
  const messageReferenceEnabled = config.features?.messageReference ?? false;
  
  if (platform === 'qq') {
    return await qqChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response,
      message.msgId,
      message.eventId
    );
  } else if (platform === 'feishu' && feishuChannel) {
    let replyTo: string | undefined;
    
    if (messageReferenceEnabled && message.id) {
      replyTo = message.id;
    }
    
    return await feishuChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response,
      replyTo
    );
  } else if (platform === 'dingtalk' && dingtalkChannel) {
    return await dingtalkChannel.sendMessage(
      message.chat.id,
      message.chat.type,
      response
    );
  }
  return null;
}

export function getFeishuChannel(): FeishuChannel | null {
  return feishuChannel;
}

export function getDingtalkChannel(): DingtalkChannel | null {
  return dingtalkChannel;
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

export async function sendCardResponse(
  platform: 'feishu',
  message: any,
  content: string,
  suggestions?: string[]
): Promise<string | null> {
  if (platform !== 'feishu' || !feishuChannel) {
    return null;
  }

  if (suggestions && suggestions.length > 0) {
    const card = CardBuilder.buildQuickReplyCard(
      content,
      suggestions,
      { original_query: message.content, session_id: message.chat.id }
    );
    
    return await feishuChannel.sendInteractiveCard(
      message.chat.id,
      message.chat.type,
      card
    );
  }

  return null;
}
