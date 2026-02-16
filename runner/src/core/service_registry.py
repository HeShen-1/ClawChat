"""
服务注册中心 - 实现服务的注册、发现、依赖注入和生命周期管理
"""

import asyncio
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, TypeVar, Generic
from datetime import datetime

from ..utils import log_info, log_error, log_warning


class ServiceStatus(Enum):
    """服务状态枚举"""
    CREATED = "created"         # 已创建
    INITIALIZING = "initializing"  # 初始化中
    READY = "ready"             # 就绪
    ERROR = "error"             # 错误
    SHUTTING_DOWN = "shutting_down"  # 关闭中
    SHUTDOWN = "shutdown"       # 已关闭


@dataclass
class ServiceHealth:
    """服务健康状态"""
    status: ServiceStatus
    uptime: float = 0.0         # 运行时间（秒）
    last_check: Optional[datetime] = None
    error_message: Optional[str] = None
    metrics: Dict[str, Any] = field(default_factory=dict)


class IService(ABC):
    """服务接口基类 - 所有服务必须实现此接口"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """服务唯一标识名称"""
        pass
    
    @property
    def dependencies(self) -> List[str]:
        """服务依赖的其他服务名称列表"""
        return []
    
    @property
    def version(self) -> str:
        """服务版本"""
        return "1.0.0"
    
    @abstractmethod
    async def initialize(self) -> None:
        """初始化服务 - 依赖注入完成后调用"""
        pass
    
    @abstractmethod
    async def shutdown(self) -> None:
        """关闭服务 - 释放资源"""
        pass
    
    def health_check(self) -> ServiceHealth:
        """健康检查 - 子类可重写"""
        return ServiceHealth(
            status=ServiceStatus.READY,
            last_check=datetime.now()
        )
    
    def on_dependency_ready(self, dependency_name: str) -> None:
        """依赖服务就绪时的回调 - 子类可重写"""
        pass


T = TypeVar('T', bound=IService)


class ServiceRegistry:
    """
    服务注册中心
    
    功能：
    1. 服务注册与注销
    2. 依赖关系管理
    3. 服务生命周期管理（初始化顺序、关闭顺序）
    4. 服务健康监控
    5. 循环依赖检测
    
    使用示例：
        registry = ServiceRegistry()
        
        # 注册服务
        registry.register(ConfigService())
        registry.register(DatabaseService(), dependencies=["config"])
        
        # 初始化所有服务
        await registry.initialize_all()
        
        # 获取服务
        config = registry.get("config")
        
        # 关闭所有服务
        await registry.shutdown_all()
    """
    
    def __init__(self):
        self._services: Dict[str, IService] = {}
        self._dependencies: Dict[str, List[str]] = {}
        self._dependents: Dict[str, Set[str]] = {}  # 反向依赖关系
        self._status: Dict[str, ServiceStatus] = {}
        self._init_order: List[str] = []
        self._health_checks: Dict[str, ServiceHealth] = {}
        self._lock = asyncio.Lock()
    
    def register(self, service: IService, dependencies: Optional[List[str]] = None) -> None:
        """
        注册服务
        
        Args:
            service: 服务实例
            dependencies: 依赖的服务名称列表
        """
        name = service.name
        
        if name in self._services:
            log_warning("ServiceRegistry", f"Service {name} already registered, overwriting")
        
        self._services[name] = service
        self._dependencies[name] = dependencies or []
        self._status[name] = ServiceStatus.CREATED
        
        # 构建反向依赖关系
        for dep in self._dependencies[name]:
            if dep not in self._dependents:
                self._dependents[dep] = set()
            self._dependents[dep].add(name)
        
        log_info("ServiceRegistry", f"Service registered", {
            "name": name,
            "version": service.version,
            "dependencies": self._dependencies[name]
        })
    
    def unregister(self, name: str) -> Optional[IService]:
        """
        注销服务
        
        Args:
            name: 服务名称
            
        Returns:
            被注销的服务实例，如果不存在返回None
        """
        if name not in self._services:
            return None
        
        # 检查是否有其他服务依赖此服务
        if name in self._dependents and self._dependents[name]:
            dependent_names = ", ".join(self._dependents[name])
            raise ValueError(f"Cannot unregister {name}: still depended by [{dependent_names}]")
        
        service = self._services.pop(name)
        self._dependencies.pop(name, None)
        self._status.pop(name, None)
        
        # 清理反向依赖
        for deps in self._dependents.values():
            deps.discard(name)
        
        log_info("ServiceRegistry", f"Service unregistered", {"name": name})
        return service
    
    def get(self, name: str) -> Optional[IService]:
        """
        获取服务实例
        
        Args:
            name: 服务名称
            
        Returns:
            服务实例，如果不存在返回None
        """
        return self._services.get(name)
    
    def get_typed(self, name: str, service_type: type[T]) -> Optional[T]:
        """
        获取指定类型的服务实例
        
        Args:
            name: 服务名称
            service_type: 期望的服务类型
            
        Returns:
            服务实例，类型不匹配或不存在返回None
        """
        service = self._services.get(name)
        if service and isinstance(service, service_type):
            return service
        return None
    
    def list_services(self) -> List[str]:
        """获取所有已注册的服务名称"""
        return list(self._services.keys())
    
    def get_status(self, name: str) -> Optional[ServiceStatus]:
        """获取服务状态"""
        return self._status.get(name)
    
    def detect_cycle(self) -> Optional[List[str]]:
        """
        检测依赖循环
        
        Returns:
            如果存在循环依赖，返回循环路径；否则返回None
        """
        visited = set()
        rec_stack = set()
        path = []
        
        def dfs(node: str) -> Optional[List[str]]:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for dep in self._dependencies.get(node, []):
                if dep not in visited:
                    result = dfs(dep)
                    if result:
                        return result
                elif dep in rec_stack:
                    # 找到循环
                    cycle_start = path.index(dep)
                    return path[cycle_start:] + [dep]
            
            path.pop()
            rec_stack.remove(node)
            return None
        
        for node in self._services:
            if node not in visited:
                result = dfs(node)
                if result:
                    return result
        
        return None
    
    def _topological_sort(self) -> List[str]:
        """
        拓扑排序 - 计算服务初始化顺序
        
        使用Kahn算法，确保依赖服务先初始化
        
        Returns:
            按初始化顺序排列的服务名称列表
        """
        # 计算入度
        in_degree = {name: len(deps) for name, deps in self._dependencies.items()}
        
        # 找到入度为0的节点（无依赖的服务）
        queue = deque([name for name, deg in in_degree.items() if deg == 0])
        result = []
        
        while queue:
            name = queue.popleft()
            result.append(name)
            
            # 减少依赖该服务的其他服务的入度
            for dependent in self._dependents.get(name, set()):
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)
        
        # 检查是否有未处理的节点（存在循环依赖）
        if len(result) != len(self._services):
            unresolved = set(self._services.keys()) - set(result)
            raise ValueError(f"Circular dependency detected among: {unresolved}")
        
        return result
    
    async def initialize_all(self) -> None:
        """
        按依赖顺序初始化所有服务
        
        1. 检测循环依赖
        2. 计算拓扑排序
        3. 按顺序初始化每个服务
        4. 注入依赖
        """
        async with self._lock:
            # 检测循环依赖
            cycle = self.detect_cycle()
            if cycle:
                raise ValueError(f"Circular dependency detected: {' -> '.join(cycle)}")
            
            # 计算初始化顺序
            self._init_order = self._topological_sort()
            
            log_info("ServiceRegistry", "Initializing services", {
                "count": len(self._init_order),
                "order": self._init_order
            })
            
            # 按顺序初始化
            for name in self._init_order:
                service = self._services[name]
                
                try:
                    self._status[name] = ServiceStatus.INITIALIZING
                    log_info("ServiceRegistry", f"Initializing service: {name}")
                    
                    # 注入依赖
                    for dep_name in self._dependencies[name]:
                        dep_service = self._services.get(dep_name)
                        if dep_service:
                            service.on_dependency_ready(dep_name)
                    
                    # 初始化服务
                    await service.initialize()
                    
                    self._status[name] = ServiceStatus.READY
                    log_info("ServiceRegistry", f"Service initialized: {name}")
                    
                    # 通知依赖该服务的其他服务
                    for dependent in self._dependents.get(name, set()):
                        if self._status.get(dependent) == ServiceStatus.INITIALIZING:
                            self._services[dependent].on_dependency_ready(name)
                    
                except Exception as e:
                    self._status[name] = ServiceStatus.ERROR
                    log_error("ServiceRegistry", f"Failed to initialize service: {name}", {"error": str(e)})
                    raise
    
    async def shutdown_all(self) -> None:
        """
        按反向依赖顺序关闭所有服务
        
        先关闭依赖其他服务的服务，避免资源泄漏
        """
        async with self._lock:
            # 反向初始化顺序关闭
            shutdown_order = reversed(self._init_order) if self._init_order else self._services.keys()
            
            log_info("ServiceRegistry", "Shutting down services")
            
            for name in shutdown_order:
                service = self._services[name]
                
                try:
                    if self._status[name] == ServiceStatus.READY:
                        self._status[name] = ServiceStatus.SHUTTING_DOWN
                        log_info("ServiceRegistry", f"Shutting down service: {name}")
                        
                        await service.shutdown()
                        
                        self._status[name] = ServiceStatus.SHUTDOWN
                        log_info("ServiceRegistry", f"Service shutdown: {name}")
                        
                except Exception as e:
                    log_error("ServiceRegistry", f"Error shutting down service: {name}", {"error": str(e)})
    
    async def health_check_all(self) -> Dict[str, ServiceHealth]:
        """
        对所有服务进行健康检查
        
        Returns:
            服务名称到健康状态的映射
        """
        results = {}
        
        for name, service in self._services.items():
            try:
                health = service.health_check()
                results[name] = health
                self._health_checks[name] = health
            except Exception as e:
                health = ServiceHealth(
                    status=ServiceStatus.ERROR,
                    error_message=str(e),
                    last_check=datetime.now()
                )
                results[name] = health
                self._health_checks[name] = health
        
        return results
    
    def get_service_info(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有服务的详细信息
        
        Returns:
            服务信息字典
        """
        info = {}
        
        for name, service in self._services.items():
            info[name] = {
                "name": name,
                "version": service.version,
                "status": self._status.get(name, ServiceStatus.CREATED).value,
                "dependencies": self._dependencies.get(name, []),
                "dependents": list(self._dependents.get(name, set())),
                "health": self._health_checks.get(name)
            }
        
        return info
