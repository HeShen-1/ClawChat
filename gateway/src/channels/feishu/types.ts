export interface FeishuConfig {
  enabled: boolean;
  appId: string;
  appSecret: string;
  encryptKey?: string;
  verificationToken?: string;
  domain?: 'feishu' | 'lark';
  dailyReport?: {
    enabled: boolean;
    targetUserId: string;
    schedule: string;
  };
}

export interface FeishuEvent {
  uuid: string;
  token: string;
  created: number;
  type: string;
  tenant_key: string;
  event: FeishuMessageEvent;
}

export interface FeishuMessageEvent {
  type: string;
  message_id: string;
  chat_id: string;
  chat_type: 'p2p' | 'group';
  sender: {
    sender_id: {
      open_id: string;
      union_id?: string;
      user_id?: string;
    };
    sender_type: string;
    tenant_key: string;
  };
  create_time: string;
  update_time?: string;
  msg_type: string;
  content: string;
  mentions?: FeishuMention[];
}

export interface FeishuMention {
  key: string;
  id: {
    open_id: string;
    union_id?: string;
    user_id?: string;
  };
  name: string;
  tenant_key: string;
}

export interface FeishuTokenResponse {
  code: number;
  msg: string;
  tenant_access_token: string;
  expire: number;
}

export interface FeishuMessageResponse {
  code: number;
  msg: string;
  data?: {
    message_id: string;
    create_time: string;
  };
}

export interface UnifiedMessage {
  id: string;
  platform: string;
  type: string;
  sender: {
    id: string;
    name: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  content: string;
  raw: any;
  timestamp: number;
}

export interface CardAction {
  type: 'button' | 'select_static' | 'select_person';
  text: string;
  action_id: string;
  value?: Record<string, any>;
  style?: 'primary' | 'default' | 'danger';
}

export interface CardConfig {
  type: 'chat' | 'guide' | 'notification';
  title: string;
  content: string;
  actions: CardAction[];
  metadata?: Record<string, any>;
}

export interface CardCallbackEvent {
  type: 'card.action.trigger';
  token: string;
  action: {
    value: Record<string, any>;
    action_id: string;
  };
  open_message_id: string;
  open_id: string;
  tenant_key: string;
}

export interface CardCallbackResponse {
  code: number;
  msg: string;
  data?: {
    message_id: string;
  };
}

export interface FeishuCardConfig {
  enabled: boolean;
  path: string;
  port: number;
}
