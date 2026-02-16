from .logger import Logger, log_info, log_error, log_warn, log_debug, LogLevel

log_warning = log_warn  # 别名，保持兼容性

__all__ = ['Logger', 'log_info', 'log_error', 'log_warn', 'log_warning', 'log_debug', 'LogLevel']
