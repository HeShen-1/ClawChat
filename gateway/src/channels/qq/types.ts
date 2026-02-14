export interface UnifiedMessage {
  id: string;
  platform: 'qq';
  type: 'text' | 'image' | 'file' | 'voice';
  sender: {
    id: string;
    name: string;
    groupId?: string;
  };
  chat: {
    id: string;
    type: 'private' | 'group';
  };
  content: string;
  raw: unknown;
  timestamp: number;
}
