export const CARD_TEMPLATES = {
  chat: {
    config: {
      wide_screen_mode: true
    }
  },
  guide: {
    config: {
      wide_screen_mode: true
    }
  },
  notification: {
    config: {
      wide_screen_mode: true
    }
  }
};

export const ACTION_STYLES = {
  primary: 'primary',
  default: 'default',
  danger: 'danger'
} as const;

export const DEFAULT_CHAT_ACTIONS = [
  { type: 'button' as const, action_id: 'view_detail', text: '查看详情', style: 'primary' as const },
  { type: 'button' as const, action_id: 'continue_chat', text: '继续对话', style: 'default' as const },
  { type: 'button' as const, action_id: 'regenerate', text: '重新生成', style: 'default' as const }
];

export const DEFAULT_GUIDE_ACTIONS = [
  { type: 'button' as const, action_id: 'guide_system', text: '🖥️ 系统控制', style: 'primary' as const },
  { type: 'button' as const, action_id: 'guide_file', text: '📁 文件管理', style: 'primary' as const },
  { type: 'button' as const, action_id: 'guide_life', text: '🗺️ 生活服务', style: 'primary' as const },
  { type: 'button' as const, action_id: 'guide_ai', text: '🤖 AI对话', style: 'primary' as const }
];
