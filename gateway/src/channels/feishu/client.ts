import * as lark from '@larksuiteoapi/node-sdk';
import axios from 'axios';
import { EventEmitter } from 'events';
import { 
  FeishuConfig, 
  FeishuMessageEvent 
} from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

const FEISHU_API = 'https://open.feishu.cn/open-apis';
const LARK_API = 'https://open.larksuite.com/open-apis';

export class FeishuClient extends EventEmitter {
  private config: FeishuConfig;
  private tenantAccessToken: string = '';
  private tokenExpiry: number = 0;
  private baseUrl: string;
  private client?: lark.Client;
  private wsClient?: any;

  constructor(config: FeishuConfig) {
    super();
    this.config = config;
    this.baseUrl = config.domain === 'lark' ? LARK_API : FEISHU_API;
  }

  async connect(): Promise<void> {
    await this.initLarkClient();
    await this.startWebSocket();
    logInfo('FeishuClient', 'Connected to Feishu');
  }

  async disconnect(): Promise<void> {
    if (this.wsClient) {
      try {
        await this.wsClient.stop();
      } catch (e) {
      }
    }
    this.tenantAccessToken = '';
    logInfo('FeishuClient', 'Disconnected');
  }

  private async initLarkClient(): Promise<void> {
    const domain = this.config.domain === 'lark' 
      ? lark.Domain.Lark 
      : lark.Domain.Feishu;

    this.client = new lark.Client({
      appId: this.config.appId,
      appSecret: this.config.appSecret,
      domain: domain,
      appType: lark.AppType.SelfBuild,
    });

    await this.refreshTenantAccessToken();
  }

  private async refreshTenantAccessToken(): Promise<void> {
    try {
      const response = await axios.post(
        `${this.baseUrl}/auth/v3/tenant_access_token/internal`,
        {
          app_id: this.config.appId,
          app_secret: this.config.appSecret,
        }
      );

      if (response.data.code !== 0) {
        throw new Error(`Failed to get token: ${response.data.msg}`);
      }

      this.tenantAccessToken = response.data.tenant_access_token;
      this.tokenExpiry = Date.now() + (response.data.expire - 300) * 1000;

      logInfo('FeishuClient', 'Token refreshed', { 
        expires_in: response.data.expire 
      });

      setTimeout(
        () => this.refreshTenantAccessToken(), 
        response.data.expire * 1000 - 300000
      );
    } catch (error) {
      logError('FeishuClient', 'Failed to refresh token', { error: String(error) });
      throw error;
    }
  }

  private async startWebSocket(): Promise<void> {
    logInfo('FeishuClient', 'Starting WebSocket connection...');

    const eventHandler = new lark.EventDispatcher({}).register({
      'im.message.receive_v1': async (data: any) => {
        logInfo('FeishuClient', 'Message received', { 
          messageId: data.message?.message_id,
          chatType: data.message?.chat_type,
          msgType: data.message?.msg_type,
        });
        this.handleMessage(data);
        return {};
      },
      'card.action.trigger': async (data: any) => {
        logInfo('FeishuClient', 'Card action triggered', {
          raw_data: JSON.stringify(data).substring(0, 500)
        });
        this.handleCardAction(data);
        return {};
      },
    });

    const domain = this.config.domain === 'lark' 
      ? lark.Domain.Lark 
      : lark.Domain.Feishu;

    this.wsClient = new lark.WSClient({
      appId: this.config.appId,
      appSecret: this.config.appSecret,
      domain: domain,
      logger: new LarkLogger(),
    });

    try {
      await this.wsClient.start({ eventDispatcher: eventHandler });
      logInfo('FeishuClient', 'WebSocket connected');
    } catch (error) {
      logError('FeishuClient', 'WebSocket connection failed', { 
        error: String(error) 
      });
      throw error;
    }
  }

  private handleCardAction(data: any): void {
    // action_id 可能在 action.action_id 或 action.value.action_id 中
    const actionId = data.action?.action_id || data.action?.value?.action_id || '';
    const actionValue = data.action?.value || {};
    // open_id 在 operator 对象中
    const openId = data.open_id || data.operator?.open_id || '';
    
    const cardEvent = {
      type: 'card.action.trigger',
      token: data.token || '',
      action: {
        value: actionValue,
        action_id: actionId,
      },
      open_message_id: data.open_message_id || '',
      open_id: openId,
      tenant_key: data.tenant_key || '',
    };
    
    logInfo('FeishuClient', 'Card action parsed', {
      action_id: actionId,
      open_id: openId,
      value: JSON.stringify(actionValue).substring(0, 200)
    });
    
    this.emit('card_action', cardEvent);
  }

  private handleMessage(data: any): void {
    try {
      const message = data.message;
      const sender = data.sender;
      
      if (!message) {
        logError('FeishuClient', 'No message in event data', { data: JSON.stringify(data).substring(0, 500) });
        return;
      }

      const messageEvent: FeishuMessageEvent = {
        type: message.message_type || 'text',
        message_id: message.message_id,
        chat_id: message.chat_id,
        chat_type: message.chat_type,
        sender: {
          sender_id: {
            open_id: sender?.sender_id?.open_id || '',
            union_id: sender?.sender_id?.union_id,
            user_id: sender?.sender_id?.user_id,
          },
          sender_type: sender?.sender_type || '',
          tenant_key: sender?.tenant_key || '',
        },
        create_time: message.create_time || String(Date.now()),
        msg_type: message.message_type || 'text',
        content: message.content || '',
        mentions: message.mentions,
      };

      logInfo('FeishuClient', 'Processing message', { 
        messageId: messageEvent.message_id,
        chatType: messageEvent.chat_type,
        msgType: messageEvent.msg_type,
      });

      if (messageEvent.msg_type === 'text') {
        this.emit('message', messageEvent);
      }
    } catch (error) {
      logError('FeishuClient', 'Failed to parse message', { error: String(error) });
    }
  }

  private markdownToFeishuPost(markdown: string): any[] {
    const lines = markdown.split('\n');
    const result: any[] = [];
    let currentParagraph: any[] = [];
    
    const pushParagraph = () => {
      if (currentParagraph.length > 0) {
        result.push([...currentParagraph]);
        currentParagraph = [];
      }
    };
    
    for (let line of lines) {
      if (line.trim() === '') {
        pushParagraph();
        continue;
      }
      
      let processedLine = line;
      
      if (processedLine.startsWith('### ')) {
        pushParagraph();
        result.push([{ tag: 'text', text: processedLine.substring(4), style: ['bold', 'underline'] }]);
        continue;
      } else if (processedLine.startsWith('## ')) {
        pushParagraph();
        result.push([{ tag: 'text', text: processedLine.substring(3), style: ['bold', 'underline'] }]);
        continue;
      } else if (processedLine.startsWith('# ')) {
        pushParagraph();
        result.push([{ tag: 'text', text: processedLine.substring(2), style: ['bold', 'underline'] }]);
        continue;
      }
      
      if (processedLine.startsWith('- ') || processedLine.startsWith('* ')) {
        pushParagraph();
        const content = processedLine.substring(2);
        result.push([
          { tag: 'text', text: '• ' },
          ...this.parseInlineMarkdown(content)
        ]);
        continue;
      }
      
      if (/^\d+\.\s/.test(processedLine)) {
        pushParagraph();
        const match = processedLine.match(/^(\d+)\.\s(.*)/);
        if (match) {
          result.push([
            { tag: 'text', text: `${match[1]}. ` },
            ...this.parseInlineMarkdown(match[2])
          ]);
        }
        continue;
      }
      
      const inlineElements = this.parseInlineMarkdown(processedLine);
      currentParagraph.push(...inlineElements);
    }
    
    pushParagraph();
    return result;
  }
  
  private parseInlineMarkdown(text: string): any[] {
    const result: any[] = [];
    let remaining = text;
    
    const patterns = [
      { regex: /\*\*([^*]+)\*\*/, style: ['bold'] },
      { regex: /\*([^*]+)\*/, style: ['italic'] },
      { regex: /`([^`]+)`/, style: ['code'] },
    ];
    
    while (remaining.length > 0) {
      let earliestMatch: RegExpExecArray | null = null;
      let earliestPattern = null;
      
      for (const pattern of patterns) {
        const m = pattern.regex.exec(remaining);
        if (m && (!earliestMatch || m.index < earliestMatch.index)) {
          earliestMatch = m;
          earliestPattern = pattern;
        }
      }
      
      if (earliestMatch && earliestPattern) {
        if (earliestMatch.index > 0) {
          result.push({ tag: 'text', text: remaining.substring(0, earliestMatch.index) });
        }
        result.push({ tag: 'text', text: earliestMatch[1], style: earliestPattern.style });
        remaining = remaining.substring(earliestMatch.index + earliestMatch[0].length);
      } else {
        result.push({ tag: 'text', text: remaining });
        break;
      }
    }
    
    return result;
  }
  
  async sendPrivateMessage(openId: string, content: string, replyTo?: string): Promise<string | null> {
    try {
      let body: any;
      
      const hasMarkdown = content.includes('**') || content.includes('*') || content.includes('`') || 
                        content.includes('#') || content.startsWith('- ') || content.startsWith('* ') || 
                        /^\d+\.\s/.test(content);
      
      if (hasMarkdown) {
        const richContent = this.markdownToFeishuPost(content);
        body = {
          receive_id: openId,
          msg_type: 'post',
          content: JSON.stringify({
            zh_cn: {
              title: '',
              content: richContent,
            },
          }),
        };
      } else {
        body = {
          receive_id: openId,
          msg_type: 'text',
          content: JSON.stringify({ text: content }),
        };
      }
      
      if (replyTo) {
        body.reply_message_id = replyTo;
      }

      const response = await axios.post(
        `${this.baseUrl}/im/v1/messages?receive_id_type=open_id`,
        body,
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send message', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Private message sent', { 
        openId, 
        messageId: response.data.data?.message_id,
        hasReply: !!replyTo
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send private message', { error: String(error) });
      return null;
    }
  }

  async sendGroupMessage(chatId: string, content: string, replyTo?: string): Promise<string | null> {
    try {
      let body: any;
      
      const hasMarkdown = content.includes('**') || content.includes('*') || content.includes('`') || 
                        content.includes('#') || content.startsWith('- ') || content.startsWith('* ') || 
                        /^\d+\.\s/.test(content);
      
      if (hasMarkdown) {
        const richContent = this.markdownToFeishuPost(content);
        body = {
          receive_id: chatId,
          msg_type: 'post',
          content: JSON.stringify({
            zh_cn: {
              title: '',
              content: richContent,
            },
          }),
        };
      } else {
        body = {
          receive_id: chatId,
          msg_type: 'text',
          content: JSON.stringify({ text: content }),
        };
      }
      
      if (replyTo) {
        body.reply_message_id = replyTo;
      }

      const response = await axios.post(
        `${this.baseUrl}/im/v1/messages?receive_id_type=chat_id`,
        body,
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send group message', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Group message sent', { 
        chatId, 
        messageId: response.data.data?.message_id,
        hasReply: !!replyTo
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send group message', { error: String(error) });
      return null;
    }
  }

  async sendRichTextMessage(
    receiveId: string, 
    receiveIdType: 'open_id' | 'chat_id', 
    title: string, 
    content: string
  ): Promise<string | null> {
    try {
      const richContent = [
        [
          { tag: 'text', text: content }
        ]
      ];

      const response = await axios.post(
        `${this.baseUrl}/im/v1/messages?receive_id_type=${receiveIdType}`,
        {
          receive_id: receiveId,
          msg_type: 'post',
          content: JSON.stringify({
            zh_cn: {
              title: title,
              content: richContent,
            },
          }),
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send rich text', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Rich text message sent', { 
        receiveId, 
        messageId: response.data.data?.message_id 
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send rich text message', { error: String(error) });
      return null;
    }
  }

  async sendCardMessage(
    receiveId: string,
    receiveIdType: 'open_id' | 'chat_id',
    cardContent: any
  ): Promise<string | null> {
    try {
      const response = await axios.post(
        `${this.baseUrl}/im/v1/messages?receive_id_type=${receiveIdType}`,
        {
          receive_id: receiveId,
          msg_type: 'interactive',
          content: JSON.stringify(cardContent),
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to send card', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Card message sent', { 
        receiveId, 
        messageId: response.data.data?.message_id 
      });

      return response.data.data?.message_id || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to send card message', { error: String(error) });
      return null;
    }
  }

  async getRootFolder(): Promise<string | null> {
    try {
      const response = await axios.get(
        `${this.baseUrl}/drive/explorer/v2/root_folder/meta`,
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to get root folder', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Root folder retrieved', { 
        token: response.data.data?.token 
      });

      return response.data.data?.token || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to get root folder', { error: String(error) });
      return null;
    }
  }

  async createFolder(name: string, parentToken?: string): Promise<string | null> {
    try {
      const response = await axios.post(
        `${this.baseUrl}/drive/v1/files/create_folder`,
        {
          folder_token: parentToken || '',
          name: name,
        },
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.data.code !== 0) {
        if (response.data.code === 1061044) {
          logInfo('FeishuClient', 'Folder already exists, trying to find it', { name });
          const existingFolder = await this.findFolderByName(name, parentToken);
          if (existingFolder) {
            return existingFolder;
          }
        }
        logError('FeishuClient', 'Failed to create folder', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Folder created', { 
        name,
        token: response.data.data?.token 
      });

      return response.data.data?.token || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to create folder', { error: String(error) });
      return null;
    }
  }

  async findFolderByName(name: string, parentToken?: string): Promise<string | null> {
    try {
      const params: any = {
        page_size: 50,
      };
      
      if (parentToken) {
        params.folder_token = parentToken;
      }

      const response = await axios.get(
        `${this.baseUrl}/drive/v1/files`,
        {
          params: params,
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to list files', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      const files = response.data.data?.files || [];
      const folder = files.find((f: any) => f.type === 'folder' && f.name === name);
      
      if (folder) {
        logInfo('FeishuClient', 'Found existing folder', { name, token: folder.token });
        return folder.token;
      }

      return null;
    } catch (error) {
      logError('FeishuClient', 'Failed to find folder', { error: String(error) });
      return null;
    }
  }

  async uploadFileToDrive(
    filePath: string, 
    fileName: string, 
    parentToken: string
  ): Promise<string | null> {
    try {
      const fs = await import('fs');
      const FormData = (await import('form-data')).default;
      
      const fileStats = fs.statSync(filePath);
      const fileSize = fileStats.size;
      
      if (fileSize > 20 * 1024 * 1024) {
        logError('FeishuClient', 'File too large, max 20MB', { size: fileSize });
        return null;
      }

      const form = new FormData();
      form.append('file_name', fileName);
      form.append('parent_type', 'explorer');
      form.append('parent_node', parentToken);
      form.append('size', String(fileSize));
      form.append('file', fs.createReadStream(filePath));

      const response = await axios.post(
        `${this.baseUrl}/drive/v1/files/upload_all`,
        form,
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            ...form.getHeaders(),
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to upload file', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'File uploaded to drive', { 
        fileName,
        fileToken: response.data.data?.file?.token 
      });

      return response.data.data?.file?.token || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to upload file to drive', { error: String(error) });
      return null;
    }
  }

  async uploadContentToDrive(
    content: string,
    fileName: string,
    parentToken: string
  ): Promise<string | null> {
    try {
      const FormData = (await import('form-data')).default;
      
      const contentBuffer = Buffer.from(content, 'utf-8');
      const fileSize = contentBuffer.length;
      
      if (fileSize > 20 * 1024 * 1024) {
        logError('FeishuClient', 'Content too large, max 20MB', { size: fileSize });
        return null;
      }

      const form = new FormData();
      form.append('file_name', fileName);
      form.append('parent_type', 'explorer');
      form.append('parent_node', parentToken);
      form.append('size', String(fileSize));
      form.append('file', contentBuffer, { filename: fileName });

      const response = await axios.post(
        `${this.baseUrl}/drive/v1/files/upload_all`,
        form,
        {
          headers: {
            'Authorization': `Bearer ${this.tenantAccessToken}`,
            ...form.getHeaders(),
          },
        }
      );

      if (response.data.code !== 0) {
        logError('FeishuClient', 'Failed to upload content', { 
          code: response.data.code, 
          msg: response.data.msg 
        });
        return null;
      }

      logInfo('FeishuClient', 'Content uploaded to drive', { 
        fileName,
        fileToken: response.data.data?.file?.token 
      });

      return response.data.data?.file?.token || null;
    } catch (error) {
      logError('FeishuClient', 'Failed to upload content to drive', { error: String(error) });
      return null;
    }
  }

  async ensureFolderExists(folderName: string, parentToken?: string): Promise<string | null> {
    let folderToken = await this.findFolderByName(folderName, parentToken);
    
    if (folderToken) {
      return folderToken;
    }
    
    return await this.createFolder(folderName, parentToken);
  }
}

interface LarkLoggerInterface {
  error: (...msg: any[]) => void | Promise<void>;
  warn: (...msg: any[]) => void | Promise<void>;
  info: (...msg: any[]) => void | Promise<void>;
  debug: (...msg: any[]) => void | Promise<void>;
  trace: (...msg: any[]) => void | Promise<void>;
}

class LarkLogger implements LarkLoggerInterface {
  trace(...msg: any[]): void {
  }

  debug(...msg: any[]): void {
  }

  info(...msg: any[]): void {
    const message = msg[0] || '';
    const args = msg.length > 1 ? msg[1] : {};
    logInfo('LarkSDK', message, args);
  }

  warn(...msg: any[]): void {
    const message = msg[0] || '';
    const args = msg.length > 1 ? msg[1] : {};
    logInfo('LarkSDK', `[WARN] ${message}`, args);
  }

  error(...msg: any[]): void {
    const message = msg[0] || '';
    const args = msg.length > 1 ? msg[1] : {};
    logError('LarkSDK', message, args);
  }
}
