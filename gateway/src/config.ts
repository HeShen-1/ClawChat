import fs from 'fs';
import path from 'path';
import YAML from 'yaml';
import 'dotenv/config';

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
  return YAML.parse(content) as Config;
}
