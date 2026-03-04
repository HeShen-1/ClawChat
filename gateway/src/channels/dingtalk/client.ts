import axios from 'axios';
import { EventEmitter } from 'events';
import { DWClient, TOPIC_ROBOT, TOPIC_CARD, RobotMessage } from 'dingtalk-stream';
import { 
  DingtalkChannelConfig, 
  DingtalkMessageEvent,
  AccessTokenResponse,
  SendMessageResponse,
  CardData
} from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

const DINGTALK_API = 'https://api.dingtalk.com';

export class DingtalkClient extends EventEmitter {
  private config: DingtalkChannelConfig;
  private accessToken: string = '';
  private tokenExpiry: number = 0;
  private dwClient: DWClient | null = null;
  private robotCode: string;

  constructor(config: DingtalkChannelConfig) {
    super();
    this.config = config;
    // robotCode 应该与 clientId 相同（都是 dingxxx 格式）
    // 如果用户错误地配置了 App ID（UUID 格式），则忽略它
    const robotCode = config.robotCode || config.clientId;
    this.robotCode = robotCode.startsWith('ding') ? robotCode : config.clientId;
    
    logInfo('DingtalkClient', 'Initialized', {
      clientId: config.clientId,
      robotCode: this.robotCode,
      providedRobotCode: config.robotCode
    });
  }

  async connect(): Promise<void> {
    await this.refreshAccessToken();
    await this.startStream();
    logInfo('DingtalkClient', 'Connected to Dingtalk');
  }

  async disconnect(): Promise<void> {
    if (this.dwClient) {
      try {
        this.dwClient.disconnect();
      } catch (e) {
      }
    }
    this.accessToken = '';
    logInfo('DingtalkClient', 'Disconnected');
  }

  private async refreshAccessToken(): Promise<void> {
    try {
      const response = await axios.post(
        `${DINGTALK_API}/v1.0/oauth2/accessToken`,
        {
          appKey: this.config.clientId,
          appSecret: this.config.clientSecret,
        }
      );

      const data = response.data as AccessTokenResponse;
      this.accessToken = data.accessToken;
      this.tokenExpiry = Date.now() + (data.expireIn - 300) * 1000;

      logInfo('DingtalkClient', 'Token refreshed', { 
        expires_in: data.expireIn 
      });

      setTimeout(
        () => this.refreshAccessToken(), 
        data.expireIn * 1000 - 300000
      );
    } catch (error) {
      logError('DingtalkClient', 'Failed to refresh token', { error: String(error) });
      throw error;
    }
  }

  private async startStream(): Promise<void> {
    try {
      this.dwClient = new DWClient({
        clientId: this.config.clientId,
        clientSecret: this.config.clientSecret,
        debug: false,
      });

      this.dwClient.registerCallbackListener(TOPIC_ROBOT, (message: any) => {
        this.handleRobotMessage(message);
      });

      this.dwClient.registerCallbackListener(TOPIC_CARD, (message: any) => {
        this.handleCardAction(message);
      });

      await this.dwClient.connect();
      
      const maxWaitTime = 10000;
      const checkInterval = 100;
      let waited = 0;
      
      while (!this.dwClient.registered && waited < maxWaitTime) {
        await new Promise(resolve => setTimeout(resolve, checkInterval));
        waited += checkInterval;
      }
      
      if (!this.dwClient.registered) {
        logError('DingtalkClient', 'Stream not registered', {
          hint: 'Check: 1. Robot capability enabled 2. Stream mode selected 3. App published'
        });
      }
    } catch (error) {
      logError('DingtalkClient', 'Stream connection failed', { error: String(error) });
      throw error;
    }
  }

  private handleRobotMessage(message: any): void {
    try {
      const data = JSON.parse(message.data);
      
      const messageEvent: DingtalkMessageEvent = {
        type: 'chat',
        msgId: data.msgId || '',
        conversationId: data.conversationId || '',
        conversationType: data.conversationType || '1',
        senderId: data.senderId || data.senderStaffId || '',
        senderNick: data.senderNick,
        senderCorpId: data.senderCorpId,
        senderStaffId: data.senderStaffId,
        senderUnionId: data.senderUnionId,
        createTime: data.createAt || Date.now(),
        content: data.text?.content || data.content || '',
        contentType: data.msgtype || 'text',
        chatbotUserId: data.chatbotUserId,
        chatbotCorpId: data.chatbotCorpId,
        atUsers: data.atUsers,
        raw: data,
      };

      logInfo('DingtalkClient', 'Message received', {
        type: messageEvent.conversationType === '1' ? 'private' : 'group',
        sender: messageEvent.senderNick || messageEvent.senderId,
        content: messageEvent.content.substring(0, 30)
      });

      this.emit('message', messageEvent);
    } catch (error) {
      logError('DingtalkClient', 'Failed to parse message', { error: String(error) });
    }
  }

  private handleCardAction(message: any): void {
    try {
      const data = JSON.parse(message.data);
      
      const cardEvent = {
        actionId: data.actionId || '',
        value: data.value || data.cardPrivateData?.params || {},
        sender: {
          id: data.userId || '',
          name: data.userNick || '',
        },
        chat: {
          id: data.conversationId || '',
          type: data.conversationType === '1' ? 'private' : 'group',
        },
        outTrackId: data.outTrackId || '',
        raw: data,
      };

      logInfo('DingtalkClient', 'Card action', { action: cardEvent.actionId });

      this.emit('card_action', cardEvent);
    } catch (error) {
      logError('DingtalkClient', 'Failed to parse card action', { error: String(error) });
    }
  }

  async sendPrivateMessage(
    userId: string, 
    content: string, 
    msgKey: string = 'sampleText'
  ): Promise<string | null> {
    try {
      let msgParam: string;
      
      if (msgKey === 'sampleMarkdown') {
        const title = content.split('\n')[0].replace(/[#*`]/g, '').substring(0, 20) || '消息';
        msgParam = JSON.stringify({ title, text: content });
      } else {
        msgParam = JSON.stringify({ content });
      }

      const requestBody = {
        robotCode: this.robotCode,
        userIds: [userId],
        msgKey,
        msgParam,
      };

      logInfo('DingtalkClient', 'Sending private message', { 
        robotCode: this.robotCode,
        userId, 
        msgKey,
        msgParamPreview: msgParam.substring(0, 100)
      });

      const response = await axios.post(
        `${DINGTALK_API}/v1.0/robot/oToMessages/batchSend`,
        requestBody,
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      const data = response.data as SendMessageResponse;
      logInfo('DingtalkClient', 'Private message sent', { userId, msgKey });
      return data.processQueryKeys?.[0] || null;
    } catch (error: any) {
      const errorData = error.response?.data;
      logError('DingtalkClient', 'Failed to send private message', { 
        status: error.response?.status,
        statusText: error.response?.statusText,
        errorData: JSON.stringify(errorData),
        message: error.message
      });
      return null;
    }
  }

  async sendGroupMessage(
    conversationId: string, 
    content: string, 
    msgKey: string = 'sampleText'
  ): Promise<string | null> {
    try {
      let msgParam: string;
      
      if (msgKey === 'sampleMarkdown') {
        const title = content.split('\n')[0].replace(/[#*`]/g, '').substring(0, 20) || '消息';
        msgParam = JSON.stringify({ title, text: content });
      } else {
        msgParam = JSON.stringify({ content });
      }

      const requestBody = {
        robotCode: this.robotCode,
        openConversationId: conversationId,
        msgKey,
        msgParam,
      };

      logInfo('DingtalkClient', 'Sending group message', { 
        robotCode: this.robotCode,
        conversationId, 
        msgKey,
        msgParamPreview: msgParam.substring(0, 100)
      });

      const response = await axios.post(
        `${DINGTALK_API}/v1.0/robot/groupMessages/send`,
        requestBody,
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      const data = response.data as SendMessageResponse;
      logInfo('DingtalkClient', 'Group message sent', { conversationId, msgKey });
      return data.processQueryKeys?.[0] || null;
    } catch (error: any) {
      const errorData = error.response?.data;
      logError('DingtalkClient', 'Failed to send group message', { 
        status: error.response?.status,
        statusText: error.response?.statusText,
        errorData: JSON.stringify(errorData),
        message: error.message
      });
      return null;
    }
  }

  async createCard(
    userId: string,
    conversationId: string,
    conversationType: '1' | '2',
    cardData: CardData,
    outTrackId: string
  ): Promise<string | null> {
    try {
      let openSpaceId = conversationId;
      if (conversationType === '2') {
        openSpaceId = conversationId.startsWith('cid') ? conversationId : `cid${conversationId}`;
      }
      
      const requestBody: any = {
        userId,
        cardTemplateId: this.config.cardTemplateId || '8ed52270-b7de-4da1-95d2-93d3e9c94cd9.schema',
        outTrackId,
        openSpaceId,
        cardData: {
          cardParamMap: {
            flowStatus: String(cardData.flowStatus),
            msgContent: cardData.msgContent,
          },
        },
      };

      if (conversationType === '2') {
        requestBody.imGroupOpenSpaceModel = {
          supportForward: true,
        };
        requestBody.imGroupOpenDeliverModel = {
          robotCode: this.config.robotCode || this.config.clientId,
        };
      } else {
        requestBody.imSingleOpenDeliverModel = {
          robotCode: this.config.robotCode || this.config.clientId,
        };
      }

      logInfo('DingtalkClient', 'Creating card', { 
        requestBody: JSON.stringify(requestBody).substring(0, 500) 
      });

      const response = await axios.post(
        `${DINGTALK_API}/v1.0/card/instances/createAndDeliver`,
        requestBody,
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      logInfo('DingtalkClient', 'Card created', { outTrackId, responseStatus: response.status });
      return outTrackId;
    } catch (error: any) {
      const errorData = error.response?.data;
      const errorStatus = error.response?.status;
      const errorMessage = error.message;
      
      logError('DingtalkClient', 'Failed to create card', { 
        status: errorStatus,
        errorData: JSON.stringify(errorData),
        message: errorMessage
      });
      return null;
    }
  }

  async updateCard(
    outTrackId: string,
    cardData: CardData,
    isFinalize: boolean = false
  ): Promise<boolean> {
    try {
      await axios.put(
        `${DINGTALK_API}/v1.0/card/streaming`,
        {
          outTrackId,
          cardData: {
            cardParamMap: cardData,
          },
          isFinalize,
        },
        {
          headers: {
            'x-acs-dingtalk-access-token': this.accessToken,
            'Content-Type': 'application/json',
          },
        }
      );

      logInfo('DingtalkClient', 'Card updated', { outTrackId, isFinalize });
      return true;
    } catch (error) {
      logError('DingtalkClient', 'Failed to update card', { error: String(error) });
      return false;
    }
  }
}
