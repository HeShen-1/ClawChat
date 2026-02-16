import datetime
import json
import os
from typing import Any, Optional
from enum import Enum


class LogLevel(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARN = "WARN"
    ERROR = "ERROR"


class Logger:
    _instance = None
    _level = LogLevel.INFO
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def set_level(cls, level: LogLevel):
        cls._level = level
    
    @staticmethod
    def _format_message(level: LogLevel, component: str, message: str, data: Optional[dict] = None) -> str:
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        level_str = f"[{level.value:5}]"
        component_str = f"[{component}]"
        
        log_line = f"{timestamp} {level_str} {component_str} {message}"
        
        if data:
            log_line += f" | {json.dumps(data, ensure_ascii=False)}"
        
        return log_line
    
    @classmethod
    def debug(cls, component: str, message: str, data: Optional[dict] = None):
        if cls._level == LogLevel.DEBUG:
            print(cls._format_message(LogLevel.DEBUG, component, message, data))
    
    @classmethod
    def info(cls, component: str, message: str, data: Optional[dict] = None):
        print(cls._format_message(LogLevel.INFO, component, message, data))
    
    @classmethod
    def warn(cls, component: str, message: str, data: Optional[dict] = None):
        print(cls._format_message(LogLevel.WARN, component, message, data))
    
    @classmethod
    def error(cls, component: str, message: str, data: Optional[dict] = None):
        print(cls._format_message(LogLevel.ERROR, component, message, data))


def log_info(component: str, message: str, data: Optional[dict] = None):
    Logger.info(component, message, data)


def log_error(component: str, message: str, data: Optional[dict] = None):
    Logger.error(component, message, data)


def log_warn(component: str, message: str, data: Optional[dict] = None):
    Logger.warn(component, message, data)


def log_debug(component: str, message: str, data: Optional[dict] = None):
    Logger.debug(component, message, data)
