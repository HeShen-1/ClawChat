import { FeishuChannel } from './index.js';
import { CardCallbackEvent } from './types.js';
import { logInfo, logError } from '../../utils/logger.js';

export type CardActionHandlerFn = (
  event: CardCallbackEvent,
  channel: FeishuChannel
) => Promise<void>;

export class CardActionHandler {
  private handlers: Map<string, CardActionHandlerFn> = new Map();
  private channel: FeishuChannel;

  constructor(channel: FeishuChannel) {
    this.channel = channel;
    this.registerDefaultHandlers();
  }

  private registerDefaultHandlers(): void {
    this.register('view_detail', this.handleViewDetail.bind(this));
    this.register('continue_chat', this.handleContinueChat.bind(this));
    this.register('regenerate', this.handleRegenerate.bind(this));
    this.register('guide_system', this.handleGuideSystem.bind(this));
    this.register('guide_file', this.handleGuideFile.bind(this));
    this.register('guide_life', this.handleGuideLife.bind(this));
    this.register('guide_ai', this.handleGuideAI.bind(this));
    this.register('view_source', this.handleViewSource.bind(this));
    this.register('share_to_group', this.handleShareToGroup.bind(this));
  }

  register(actionId: string, handler: CardActionHandlerFn): void {
    this.handlers.set(actionId, handler);
    logInfo('CardActionHandler', `Registered handler for action: ${actionId}`);
  }

  async handle(event: CardCallbackEvent): Promise<void> {
    const actionId = event.action.action_id;
    const handler = this.handlers.get(actionId);

    if (handler) {
      logInfo('CardActionHandler', 'Executing handler', { actionId, open_id: event.open_id });
      await handler(event, this.channel);
    } else {
      logError('CardActionHandler', 'No handler found for action', { actionId });
      await this.handleUnknownAction(event);
    }
  }

  private async handleViewDetail(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const value = event.action.value;
    const detailContent = `**详细信息**\n\n${JSON.stringify(value, null, 2)}`;
    
    await channel.sendMessage(
      event.open_id,
      'private',
      detailContent
    );
  }

  private async handleContinueChat(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    await channel.sendMessage(
      event.open_id,
      'private',
      '请继续输入您的问题，我会为您解答。'
    );
  }

  private async handleRegenerate(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const value = event.action.value;
    const originalQuery = value?.original_query || value?.query;
    
    if (originalQuery) {
      await channel.sendMessage(
        event.open_id,
        'private',
        `正在重新生成回复: "${originalQuery}"\n\n请稍候...`
      );
    } else {
      await channel.sendMessage(
        event.open_id,
        'private',
        '无法获取原始问题，请重新输入。'
      );
    }
  }

  private async handleGuideSystem(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**🖥️ 系统控制功能**

可用指令：
- /锁屏 - 锁定电脑屏幕
- /音量 50 - 设置音量（0-100）
- /静音 - 切换静音状态
- /系统状态 - 查看系统资源使用情况
- /电池状态 - 查看电池信息
- /截图 - 截取屏幕

请输入指令或直接告诉我您想做什么。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleGuideFile(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**📁 文件管理功能**

可用指令：
- /文件列表 D:/ - 查看目录文件列表
- /创建文件夹 路径 - 创建新文件夹
- /下载 URL - 下载文件到电脑

请输入指令或直接告诉我您想做什么。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleGuideLife(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**🗺️ 生活服务功能**

可用指令：
- /设置位置 地址 - 设置当前位置
- /上网 - 搜索附近网吧
- /吃饭 - 搜索附近餐厅
- /娱乐 - 搜索娱乐场所
- /洗脚 - 搜索洗浴按摩场所

请先设置位置，然后告诉我您需要什么服务。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleGuideAI(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const guideContent = `**🤖 AI对话功能**

您可以直接与我对话，我会：
- 回答您的问题
- 帮您分析问题
- 提供建议和方案
- 翻译文本
- 整理会议纪要

请直接输入您想问的问题。`;

    await channel.sendMessage(event.open_id, 'private', guideContent);
  }

  private async handleViewSource(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    const value = event.action.value;
    const sourceUrl = value?.url || value?.source_url;
    
    if (sourceUrl) {
      await channel.sendMessage(
        event.open_id,
        'private',
        `原文链接: ${sourceUrl}`
      );
    } else {
      await channel.sendMessage(
        event.open_id,
        'private',
        '暂无原文链接'
      );
    }
  }

  private async handleShareToGroup(event: CardCallbackEvent, channel: FeishuChannel): Promise<void> {
    await channel.sendMessage(
      event.open_id,
      'private',
      '分享功能开发中，敬请期待...'
    );
  }

  private async handleUnknownAction(event: CardCallbackEvent): Promise<void> {
    logError('CardActionHandler', 'Unknown action received', {
      action_id: event.action.action_id,
      value: event.action.value
    });

    await this.channel.sendMessage(
      event.open_id,
      'private',
      '抱歉，该功能暂不支持。'
    );
  }

  getRegisteredActions(): string[] {
    return Array.from(this.handlers.keys());
  }
}
