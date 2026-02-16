"""
服务基类 - 所有服务的抽象基类
"""

from abc import ABC
from typing import List, Any
from ..core.service_registry import IService, ServiceHealth, ServiceStatus


class BaseService(IService, ABC):
    """
    服务基类
    
    提供服务的通用实现，子类只需重写必要的方法
    """
    
    name: str = "base_service"
    version: str = "1.0.0"
    
    def __init__(self):
        self._initialized = False
        self._dependencies_resolved: set = set()
    
    @property
    def dependencies(self) -> List[str]:
        """服务依赖列表 - 子类可重写"""
        return []
    
    async def initialize(self) -> None:
        """
        初始化服务
        
        子类应重写此方法实现具体的初始化逻辑
        """
        self._initialized = True
    
    async def shutdown(self) -> None:
        """
        关闭服务
        
        子类应重写此方法实现资源释放
        """
        self._initialized = False
    
    def health_check(self) -> ServiceHealth:
        """健康检查"""
        status = ServiceStatus.READY if self._initialized else ServiceStatus.ERROR
        return ServiceHealth(
            status=status,
            uptime=0.0
        )
    
    def on_dependency_ready(self, dependency_name: str) -> None:
        """
        依赖服务就绪回调
        
        Args:
            dependency_name: 就绪的依赖服务名称
        """
        self._dependencies_resolved.add(dependency_name)
    
    def is_ready(self) -> bool:
        """检查服务是否就绪"""
        return self._initialized
