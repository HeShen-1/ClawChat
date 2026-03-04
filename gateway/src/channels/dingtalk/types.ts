export interface DingtalkTriggerConfig {
  group: {
    at: boolean;
    keyword: string[];
    prefix: string[];
  };
  private: {
    enabled: boolean;
  };
}

export interface DingtalkChannelConfig {
  enabled: boolean;
  clientId: string;
  clientSecret: string;
  robotCode?: string;
  corpId?: string;
  agentId?: string;
  trigger: DingtalkTriggerConfig;
  messageType?: 'markdown' | 'card';
  cardTemplateId?: string;
  cardTemplateKey?: string;
}

export interface DingtalkMessageEvent {
  type: string;
  msgId: string;
  conversationId: string;
  conversationType: '1' | '2';
  senderId: string;
  senderNick?: string;
  senderCorpId?: string;
  senderStaffId?: string;
  senderUnionId?: string;
  createTime: number;
  content: string;
  contentType: string;
  chatbotUserId?: string;
  chatbotCorpId?: string;
  atUsers?: Array<{
    dingtalkId: string;
    staffId?: string;
    unionId?: string;
  }>;
  raw: any;
}

export interface UnifiedMessage {
  id: string;
  platform: 'dingtalk';
  type: 'text' | 'markdown' | 'interactive';
  content: string;
  sender: {
    id: string;
    name: string;
    unionId?: string;
    staffId?: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  timestamp: number;
  raw: DingtalkMessageEvent;
}

export interface CardActionEvent {
  actionId: string;
  value: Record<string, any>;
  sender: {
    id: string;
    name: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  outTrackId: string;
  raw: any;
}

export interface AccessTokenResponse {
  accessToken: string;
  expireIn: number;
}

export interface SendMessageResponse {
  processQueryKeys: string[];
}

export interface CardData {
  flowStatus: number;
  msgContent: string;
  [key: string]: any;
}
