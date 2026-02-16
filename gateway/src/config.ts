import fs from 'fs';
import path from 'path';
import YAML from 'yaml';
import { config } from 'dotenv';

// 从项目根目录加载 .env 文件
const envPath = path.resolve(process.cwd(), '../.env');
config({ path: envPath });

export interface GatewayConfig {
  host: string;
  port: number;
  httpPort: number;
}

export interface RunnerConfig {
  host: string;
  port: number;
}

export interface QQTriggerConfig {
  group: { at: boolean; keyword: string[] };
  private: { enabled: boolean };
}

export interface QQOfficialChannelConfig {
  enabled: boolean;
  appId: string;
  appSecret: string;
  trigger: QQTriggerConfig;
}

export interface Config {
  gateway: GatewayConfig;
  runner: RunnerConfig;
  channels: {
    'qq-official': QQOfficialChannelConfig;
  };
}

export function loadConfig(): Config {
  const configPath = path.resolve(process.cwd(), '../config.yaml');
  const content = fs.readFileSync(configPath, 'utf-8');
  const config = YAML.parse(content) as Config;

  // 从环境变量覆盖敏感配置
  const envAppId = process.env.QQ_OFFICIAL_APP_ID;
  const envAppSecret = process.env.QQ_OFFICIAL_APP_SECRET;

  if (envAppId) {
    config.channels['qq-official'].appId = envAppId;
  }
  if (envAppSecret) {
    config.channels['qq-official'].appSecret = envAppSecret;
  }

  return config;
}
