import fs from 'fs';
import path from 'path';
import YAML from 'yaml';

export interface Config {
  gateway: {
    host: string;
    port: number;
    httpPort: number;
  };
  runner: {
    host: string;
    port: number;
  };
  channels: {
    qq: {
      enabled: boolean;
      wsEndpoint: string;
      trigger: {
        group: { at: boolean; keyword: string[] };
        private: { enabled: boolean };
      };
    };
  };
}

export function loadConfig(): Config {
  const configPath = path.resolve(process.cwd(), '../config.yaml');
  const content = fs.readFileSync(configPath, 'utf-8');
  return YAML.parse(content) as Config;
}
