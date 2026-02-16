export interface QQOfficialConfig {
  appId: string;
  appSecret: string;
  trigger: {
    group: { at: boolean; keyword: string[] };
    private: { enabled: boolean };
  };
}

export interface GatewayEvent {
  op: number;
  d: any;
  s: number | null;
  t: string;
}

export interface MessageEvent {
  id: string;
  event_id?: string;
  channel_id?: string;
  guild_id?: string;
  group_openid?: string;
  content: string;
  author: {
    id: string;
    username: string;
    member_openid?: string;
    user_openid?: string;
  };
  message_type: number;
  src_guild_id?: string;
}

export enum OpCode {
  Dispatch = 0,
  Heartbeat = 1,
  Identify = 2,
  Resume = 6,
  Reconnect = 7,
  InvalidSession = 9,
  Hello = 10,
  HeartbeatACK = 11,
}

export enum MessageType {
  Text = 0,
  Image = 1,
  Audio = 2,
  Video = 3,
  File = 4,
  Mixed = 10,
}
