/**
 * 平台适配器基类 - 定义所有平台适配器必须实现的接口
 * 
 * 设计原则：
 * 1. 统一的消息模型，屏蔽平台差异
 * 2. 支持多平台同时接入
 * 3. 插件化架构，易于扩展新平台
 */

import { EventEmitter } from 'events';

// ==================== 统一消息模型 ====================

export type MessageType = 'text' | 'image' | 'file' | 'voice' | 'video' | 'location' | 'command';
export type ChatType = 'private' | 'group' | 'channel';

export interface User {
  id: string;
  name: string;
  avatar?: string;
  platform: string;
}

export interface Chat {
  id: string;
  type: ChatType;
  name?: string;
  platform: string;
}

export interface IncomingMessage {
  id: string;
  platform: string;
  type: MessageType;
  content: string;
  sender: User;
  chat: Chat;
  timestamp: number;
  raw: any;  // 保留原始消息用于平台特定操作
  mentions?: User[];  // @提及的用户
  replyTo?: string;  // 回复的消息ID
}

export interface OutgoingMessage {
  type: MessageType;
  content: string;
  target: Chat;
  replyTo?: string;
  mentions?: string[];
}

// ==================== 平台能力定义 ====================

export interface PlatformCapabilities {
  supportText: boolean;
  supportImage: boolean;
  supportFile: boolean;
  supportVoice: boolean;
  supportVideo: boolean;
  supportLocation: boolean;
  supportMention: boolean;
  supportReply: boolean;
  supportGroup: boolean;
  supportPrivate: boolean;
  maxMessageLength: number;
  maxFileSize: number;
}

export interface PlatformInfo {
  name: string;
  version: string;
  capabilities: PlatformCapabilities;
}

// ==================== 适配器配置 ====================

export interface AdapterConfig {
  enabled: boolean;
  appId?: string;
  appSecret?: string;
  token?: string;
  webhookUrl?: string;
  apiEndpoint?: string;
  timeout?: number;
  retryAttempts?: number;
  [key: string]: any;  // 平台特定配置
}

// ==================== 抽象适配器基类 ====================

export abstract class PlatformAdapter extends EventEmitter {
  protected config: AdapterConfig;
  protected connected: boolean = false;
  protected info: PlatformInfo;

  constructor(config: AdapterConfig) {
    super();
    this.config = config;
    this.info = this.defineCapabilities();
  }

  // ==================== 抽象方法 - 子类必须实现 ====================

  /**
   * 定义平台能力
   */
  protected abstract defineCapabilities(): PlatformInfo;

  /**
   * 建立平台连接
   */
  abstract connect(): Promise<void>;

  /**
   * 断开平台连接
   */
  abstract disconnect(): Promise<void>;

  /**
   * 发送消息
   */
  abstract sendMessage(message: OutgoingMessage): Promise<void>;

  /**
   * 将平台原始消息转换为统一格式
   */
  protected abstract normalizeMessage(rawMessage: any): IncomingMessage;

  // ==================== 通用方法 ====================

  /**
   * 获取平台信息
   */
  getPlatformInfo(): PlatformInfo {
    return this.info;
  }

  /**
   * 检查是否已连接
   */
  isConnected(): boolean {
    return this.connected;
  }

  /**
   * 检查平台是否支持某功能
   */
  supports(capability: keyof PlatformCapabilities): boolean {
    return this.info.capabilities[capability] as boolean;
  }

  /**
   * 处理收到的原始消息
   * 子类应在收到消息时调用此方法
   */
  protected handleIncomingMessage(rawMessage: any): void {
    try {
      const message = this.normalizeMessage(rawMessage);
      this.emit('message', message);
    } catch (error) {
      this.emit('error', error);
    }
  }

  /**
   * 验证配置
   */
  protected validateConfig(): boolean {
    return this.config.enabled === true;
  }

  // ==================== 重连机制 ====================

  /**
   * 带重试的连接
   * 
   * 使用指数退避算法进行重连
   * 
   * @param maxRetries 最大重试次数，默认3次
   * @param baseDelay 基础延迟毫秒数，默认1000ms
   * @param maxDelay 最大延迟毫秒数，默认30000ms
   */
  async connectWithRetry(
    maxRetries: number = 3,
    baseDelay: number = 1000,
    maxDelay: number = 30000
  ): Promise<void> {
    let lastError: Error | null = null;
    
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        await this.connect();
        if (attempt > 0) {
          this.emit('reconnected', { attempt });
        }
        return;
      } catch (error) {
        lastError = error as Error;
        
        if (attempt < maxRetries) {
          const delay = Math.min(baseDelay * Math.pow(2, attempt), maxDelay);
          this.emit('retry', { 
            attempt: attempt + 1, 
            maxRetries, 
            delay,
            error: lastError 
          });
          await this.sleep(delay);
        }
      }
    }
    
    this.emit('connection_failed', { 
      attempts: maxRetries + 1, 
      error: lastError 
    });
    throw lastError || new Error('Connection failed after retries');
  }

  /**
   * 自动重连
   * 
   * 当连接断开时自动尝试重连
   * 
   * @param options 重连选项
   */
  enableAutoReconnect(options: {
    maxRetries?: number;
    baseDelay?: number;
    maxDelay?: number;
    onReconnect?: () => void;
    onFailed?: (error: Error) => void;
  } = {}): void {
    const { maxRetries = 5, baseDelay = 1000, maxDelay = 60000, onReconnect, onFailed } = options;
    
    this.on('disconnected', async () => {
      try {
        await this.connectWithRetry(maxRetries, baseDelay, maxDelay);
        onReconnect?.();
      } catch (error) {
        onFailed?.(error as Error);
      }
    });
  }

  /**
   * 延迟函数
   */
  protected sleep(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
  }

  // ==================== 可选重写方法 ====================

  /**
   * 发送文本消息（便捷方法）
   */
  async sendText(chatId: string, content: string, chatType: ChatType = 'private'): Promise<void> {
    await this.sendMessage({
      type: 'text',
      content,
      target: {
        id: chatId,
        type: chatType,
        platform: this.info.name
      }
    });
  }

  /**
   * 获取用户详情（可选实现）
   */
  async getUserInfo(userId: string): Promise<User | null> {
    return null;  // 默认不支持
  }

  /**
   * 获取群组详情（可选实现）
   */
  async getChatInfo(chatId: string): Promise<Chat | null> {
    return null;  // 默认不支持
  }

  /**
   * 上传文件（可选实现）
   */
  async uploadFile(filePath: string): Promise<string> {
    throw new Error('Upload not supported');
  }

  /**
   * 下载文件（可选实现）
   */
  async downloadFile(fileId: string, savePath: string): Promise<void> {
    throw new Error('Download not supported');
  }
}

// ==================== 适配器工厂 ====================

export type AdapterConstructor = new (config: AdapterConfig) => PlatformAdapter;

export class AdapterFactory {
  private static adapters: Map<string, AdapterConstructor> = new Map();

  /**
   * 注册适配器
   */
  static register(platform: string, adapterClass: AdapterConstructor): void {
    this.adapters.set(platform, adapterClass);
    console.log(`[AdapterFactory] Registered adapter for platform: ${platform}`);
  }

  /**
   * 创建适配器实例
   */
  static create(platform: string, config: AdapterConfig): PlatformAdapter {
    const AdapterClass = this.adapters.get(platform);
    if (!AdapterClass) {
      throw new Error(`No adapter registered for platform: ${platform}`);
    }
    return new AdapterClass(config);
  }

  /**
   * 获取已注册的平台列表
   */
  static getRegisteredPlatforms(): string[] {
    return Array.from(this.adapters.keys());
  }

  /**
   * 检查平台是否已注册
   */
  static isRegistered(platform: string): boolean {
    return this.adapters.has(platform);
  }
}

// ==================== 消息转换工具 ====================

export class MessageTransformer {
  /**
   * 转义Markdown特殊字符
   */
  static escapeMarkdown(text: string): string {
    return text
      .replace(/\\/g, '\\\\')
      .replace(/\*/g, '\\*')
      .replace(/_/g, '\\_')
      .replace(/\[/g, '\\[')
      .replace(/\]/g, '\\]')
      .replace(/\(/g, '\\(')
      .replace(/\)/g, '\\)')
      .replace(/`/g, '\\`');
  }

  /**
   * 将Markdown转换为纯文本
   */
  static markdownToPlainText(markdown: string): string {
    return markdown
      .replace(/\*\*(.*?)\*\*/g, '$1')
      .replace(/\*(.*?)\*/g, '$1')
      .replace(/`(.*?)`/g, '$1')
      .replace(/\[(.*?)\]\(.*?\)/g, '$1')
      .replace(/#+\s*/g, '')
      .replace(/\n\n+/g, '\n');
  }

  /**
   * 截断消息到指定长度
   */
  static truncate(text: string, maxLength: number, suffix: string = '...'): string {
    if (text.length <= maxLength) {
      return text;
    }
    return text.substring(0, maxLength - suffix.length) + suffix;
  }
}
