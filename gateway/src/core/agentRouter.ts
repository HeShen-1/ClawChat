import { logInfo, logError } from '../utils/logger.js';

export type AgentType = 'default' | 'command' | 'daily_report' | 'location' | 'chat';

export interface AgentRouteResult {
  agentType: AgentType;
  confidence: number;
  metadata: Record<string, any>;
}

export interface MessageContext {
  content: string;
  platform: 'qq' | 'feishu' | 'dingtalk';
  chatType: 'private' | 'group';
  chatId: string;
  userId?: string;
  timestamp: number;
}

export class AgentRouter {
  private commandPatterns: Map<RegExp, AgentType> = new Map();
  private keywordPatterns: Map<string, AgentType> = new Map();
  private routingStats: Map<AgentType, number> = new Map();

  constructor() {
    this._initializePatterns();
  }

  private _initializePatterns(): void {
    this.commandPatterns.set(/^\/[\u4e00-\u9fa5a-zA-Z]+/, 'command');
    this.commandPatterns.set(/^\/help/i, 'command');
    this.commandPatterns.set(/^\/status/i, 'command');
    this.commandPatterns.set(/^\/daily/i, 'daily_report');
    
    this.keywordPatterns.set('日报', 'daily_report');
    this.keywordPatterns.set('AI日报', 'daily_report');
    this.keywordPatterns.set('今日AI', 'daily_report');
    this.keywordPatterns.set('设置位置', 'location');
    this.keywordPatterns.set('定位', 'location');
    this.keywordPatterns.set('我在', 'location');
    this.keywordPatterns.set('吃饭', 'location');
    this.keywordPatterns.set('喝咖啡', 'location');
    this.keywordPatterns.set('上网', 'location');
    this.keywordPatterns.set('娱乐', 'location');
    this.keywordPatterns.set('洗脚', 'location');
  }

  route(context: MessageContext): AgentRouteResult {
    const { content, platform, chatType } = context;
    
    for (const [pattern, agentType] of this.commandPatterns) {
      if (pattern.test(content)) {
        this._recordRouting(agentType);
        return {
          agentType,
          confidence: 1.0,
          metadata: {
            matchedPattern: pattern.source,
            platform,
            chatType
          }
        };
      }
    }
    
    for (const [keyword, agentType] of this.keywordPatterns) {
      if (content.includes(keyword)) {
        this._recordRouting(agentType);
        return {
          agentType,
          confidence: 0.8,
          metadata: {
            matchedKeyword: keyword,
            platform,
            chatType
          }
        };
      }
    }
    
    if (chatType === 'group') {
      this._recordRouting('chat');
      return {
        agentType: 'chat',
        confidence: 0.6,
        metadata: {
          reason: 'group_chat_default',
          platform
        }
      };
    }
    
    this._recordRouting('default');
    return {
      agentType: 'default',
      confidence: 0.5,
      metadata: {
        reason: 'no_match_default',
        platform
      }
    };
  }

  routeByPlatform(context: MessageContext): AgentRouteResult {
    const baseResult = this.route(context);
    
    if (context.platform === 'feishu') {
      if (baseResult.agentType === 'default' || baseResult.agentType === 'chat') {
        if (context.content.length > 100) {
          return {
            agentType: 'chat',
            confidence: 0.7,
            metadata: {
              ...baseResult.metadata,
              platformOverride: 'feishu_long_message'
            }
          };
        }
      }
    }
    
    if (context.platform === 'qq') {
      if (context.chatType === 'group') {
        return {
          agentType: baseResult.agentType,
          confidence: Math.min(baseResult.confidence + 0.1, 1.0),
          metadata: {
            ...baseResult.metadata,
            platformBoost: 'qq_group'
          }
        };
      }
    }
    
    return baseResult;
  }

  private _recordRouting(agentType: AgentType): void {
    const current = this.routingStats.get(agentType) || 0;
    this.routingStats.set(agentType, current + 1);
  }

  getRoutingStats(): Record<AgentType, number> {
    const stats: Record<AgentType, number> = {
      default: 0,
      command: 0,
      daily_report: 0,
      location: 0,
      chat: 0
    };
    
    for (const [agentType, count] of this.routingStats) {
      stats[agentType] = count;
    }
    
    return stats;
  }

  getMostUsedAgent(): AgentType {
    let maxCount = 0;
    let maxAgent: AgentType = 'default';
    
    for (const [agentType, count] of this.routingStats) {
      if (count > maxCount) {
        maxCount = count;
        maxAgent = agentType;
      }
    }
    
    return maxAgent;
  }

  resetStats(): void {
    this.routingStats.clear();
  }
}

export const agentRouter = new AgentRouter();
