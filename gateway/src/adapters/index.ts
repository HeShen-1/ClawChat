/**
 * 平台适配器入口
 * 
 * 导出所有适配器和工厂类
 */

// 基础类和接口
export {
  PlatformAdapter,
  AdapterFactory,
  AdapterConfig,
  PlatformInfo,
  PlatformCapabilities,
  IncomingMessage,
  OutgoingMessage,
  User,
  Chat,
  MessageType,
  ChatType,
  MessageTransformer
} from './base';

// 企业微信适配器
export { WeComAdapter, registerWeComAdapter } from './wecom';

// 飞书适配器
export { FeishuAdapter, registerFeishuAdapter } from './feishu';

// ==================== 自动注册所有适配器 ====================

import { AdapterFactory } from './base';
import { registerWeComAdapter } from './wecom';
import { registerFeishuAdapter } from './feishu';

/**
 * 注册所有可用的平台适配器
 */
export function registerAllAdapters(): void {
  console.log('[Adapters] Registering all platform adapters...');
  
  // 注册企业微信适配器
  try {
    registerWeComAdapter();
  } catch (error) {
    console.error('[Adapters] Failed to register WeCom adapter:', error);
  }
  
  // 注册飞书适配器
  try {
    registerFeishuAdapter();
  } catch (error) {
    console.error('[Adapters] Failed to register Feishu adapter:', error);
  }
  
  console.log('[Adapters] All adapters registered:', AdapterFactory.getRegisteredPlatforms());
}

// 自动注册（如果直接导入此模块）
// registerAllAdapters();
