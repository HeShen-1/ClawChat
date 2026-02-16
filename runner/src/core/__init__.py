"""
核心引擎模块
包含服务注册中心、指令解析引擎、权限管理等核心组件
"""

from .service_registry import ServiceRegistry, IService, ServiceHealth, ServiceStatus
from .command_engine import (
    CommandEngine, 
    CommandDefinition, 
    CommandResult,
    CommandRegistry,
    CommandParser,
    CommandExecutor,
    ExecutionContext,
    Parameter,
    ParameterType,
    CommandCategory
)
from .permission import PermissionValidator, Permission, User, Role

__all__ = [
    # 服务注册
    'ServiceRegistry',
    'IService',
    'ServiceHealth',
    'ServiceStatus',
    # 指令引擎
    'CommandEngine',
    'CommandDefinition',
    'CommandResult',
    'CommandRegistry',
    'CommandParser',
    'CommandExecutor',
    'ExecutionContext',
    'Parameter',
    'ParameterType',
    'CommandCategory',
    # 权限管理
    'PermissionValidator',
    'Permission',
    'User',
    'Role'
]
