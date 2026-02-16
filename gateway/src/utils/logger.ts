export enum LogLevel {
  DEBUG = 'DEBUG',
  INFO = 'INFO',
  WARN = 'WARN',
  ERROR = 'ERROR',
}

interface LogData {
  [key: string]: unknown;
}

class Logger {
  private static instance: Logger;
  private level: LogLevel = LogLevel.INFO;

  private constructor() {}

  static getInstance(): Logger {
    if (!Logger.instance) {
      Logger.instance = new Logger();
    }
    return Logger.instance;
  }

  setLevel(level: LogLevel): void {
    this.level = level;
  }

  private formatMessage(level: LogLevel, component: string, message: string, data?: LogData): string {
    const timestamp = new Date().toISOString().replace('T', ' ').substring(0, 23);
    const levelStr = `[${level.padEnd(5)}]`;
    const componentStr = `[${component}]`;
    
    let logLine = `${timestamp} ${levelStr} ${componentStr} ${message}`;
    
    if (data && Object.keys(data).length > 0) {
      logLine += ` | ${JSON.stringify(data)}`;
    }
    
    return logLine;
  }

  debug(component: string, message: string, data?: LogData): void {
    if (this.level === LogLevel.DEBUG) {
      console.log(this.formatMessage(LogLevel.DEBUG, component, message, data));
    }
  }

  info(component: string, message: string, data?: LogData): void {
    console.log(this.formatMessage(LogLevel.INFO, component, message, data));
  }

  warn(component: string, message: string, data?: LogData): void {
    console.log(this.formatMessage(LogLevel.WARN, component, message, data));
  }

  error(component: string, message: string, data?: LogData): void {
    console.log(this.formatMessage(LogLevel.ERROR, component, message, data));
  }
}

const logger = Logger.getInstance();

export function logInfo(component: string, message: string, data?: LogData): void {
  logger.info(component, message, data);
}

export function logError(component: string, message: string, data?: LogData): void {
  logger.error(component, message, data);
}

export function logWarn(component: string, message: string, data?: LogData): void {
  logger.warn(component, message, data);
}

export function logDebug(component: string, message: string, data?: LogData): void {
  logger.debug(component, message, data);
}

export { Logger };
