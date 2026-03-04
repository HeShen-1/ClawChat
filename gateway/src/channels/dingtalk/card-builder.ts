import { CardData } from './types.js';

export class CardBuilder {
  static buildAICard(content: string, flowStatus: number = 2): CardData {
    return {
      flowStatus,
      msgContent: content,
    };
  }

  static buildProcessingCard(): CardData {
    return {
      flowStatus: 1,
      msgContent: '正在处理中...',
    };
  }

  static buildStreamingCard(content: string): CardData {
    return {
      flowStatus: 2,
      msgContent: content,
    };
  }

  static buildFinishedCard(content: string): CardData {
    return {
      flowStatus: 3,
      msgContent: content,
    };
  }

  static buildErrorCard(error: string): CardData {
    return {
      flowStatus: 5,
      msgContent: `❌ 处理失败: ${error}`,
    };
  }
}
