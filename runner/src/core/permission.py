"""
权限管理系统 - 实现用户权限验证和访问控制
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, List, Optional, Set, Any
from datetime import datetime
import json
import os

from ..utils import log_info, log_warning


class Permission(Enum):
    """权限枚举"""
    # 系统控制权限
    SYSTEM_CONTROL = "system.control"           # 系统控制
    SYSTEM_SHUTDOWN = "system.shutdown"         # 关机/重启
    SYSTEM_LOCK = "system.lock"                 # 锁屏
    
    # 文件管理权限
    FILE_READ = "file.read"                     # 读取文件
    FILE_WRITE = "file.write"                   # 写入文件
    FILE_DELETE = "file.delete"                 # 删除文件
    FILE_EXECUTE = "file.execute"               # 执行文件
    
    # 信息查询权限
    INFO_QUERY = "info.query"                   # 查询系统信息
    INFO_SCREENSHOT = "info.screenshot"         # 截图
    INFO_PROCESS = "info.process"               # 查看进程
    
    # 自动化权限
    AUTOMATION_TASK = "automation.task"         # 定时任务
    AUTOMATION_SCRIPT = "automation.script"     # 执行脚本
    
    # 多媒体权限
    MEDIA_CONTROL = "media.control"             # 媒体控制
    
    # 网络权限
    NETWORK_ACCESS = "network.access"           # 网络访问
    
    # 生活服务权限
    LIFE_SERVICE = "life.service"               # 生活服务
    
    # AI权限
    AI_CHAT = "ai.chat"                         # AI对话
    
    # 管理员权限
    ADMIN = "admin"                             # 所有权限


@dataclass
class User:
    """用户定义"""
    id: str                                     # 用户唯一标识
    name: str                                   # 用户名称
    platform: str                               # 来源平台
    permissions: Set[Permission] = field(default_factory=set)
    roles: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    last_access: Optional[datetime] = None
    is_whitelisted: bool = False                # 是否在白名单
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Role:
    """角色定义"""
    name: str
    permissions: Set[Permission] = field(default_factory=set)
    description: str = ""
    parent_roles: List[str] = field(default_factory=list)


class IPermissionBackend(ABC):
    """权限后端接口"""
    
    @abstractmethod
    async def get_user(self, user_id: str, platform: str) -> Optional[User]:
        """获取用户信息"""
        pass
    
    @abstractmethod
    async def save_user(self, user: User) -> None:
        """保存用户信息"""
        pass
    
    @abstractmethod
    async def get_role(self, role_name: str) -> Optional[Role]:
        """获取角色信息"""
        pass


class JsonFileBackend(IPermissionBackend):
    """JSON文件权限后端"""
    
    def __init__(self, data_dir: str = "./data"):
        self.data_dir = data_dir
        self.users_file = os.path.join(data_dir, "users.json")
        self.roles_file = os.path.join(data_dir, "roles.json")
        self._users: Dict[str, Dict] = {}
        self._roles: Dict[str, Dict] = {}
        self._load_data()
    
    def _load_data(self):
        """加载数据"""
        if os.path.exists(self.users_file):
            with open(self.users_file, 'r', encoding='utf-8') as f:
                self._users = json.load(f)
        
        if os.path.exists(self.roles_file):
            with open(self.roles_file, 'r', encoding='utf-8') as f:
                self._roles = json.load(f)
        else:
            # 创建默认角色
            self._roles = {
                "admin": {
                    "name": "admin",
                    "permissions": ["admin"],
                    "description": "管理员"
                },
                "user": {
                    "name": "user",
                    "permissions": [
                        "ai.chat",
                        "life.service",
                        "info.query"
                    ],
                    "description": "普通用户"
                },
                "guest": {
                    "name": "guest",
                    "permissions": ["ai.chat"],
                    "description": "访客"
                }
            }
            self._save_roles()
    
    def _save_users(self):
        """保存用户数据"""
        os.makedirs(self.data_dir, exist_ok=True)
        with open(self.users_file, 'w', encoding='utf-8') as f:
            json.dump(self._users, f, ensure_ascii=False, indent=2)
    
    def _save_roles(self):
        """保存角色数据"""
        os.makedirs(self.data_dir, exist_ok=True)
        with open(self.roles_file, 'w', encoding='utf-8') as f:
            json.dump(self._roles, f, ensure_ascii=False, indent=2)
    
    async def get_user(self, user_id: str, platform: str) -> Optional[User]:
        """获取用户"""
        key = f"{platform}:{user_id}"
        user_data = self._users.get(key)
        
        if not user_data:
            return None
        
        return User(
            id=user_id,
            name=user_data.get("name", ""),
            platform=platform,
            permissions={Permission(p) for p in user_data.get("permissions", [])},
            roles=user_data.get("roles", []),
            is_whitelisted=user_data.get("is_whitelisted", False),
            metadata=user_data.get("metadata", {})
        )
    
    async def save_user(self, user: User) -> None:
        """保存用户"""
        key = f"{user.platform}:{user.id}"
        self._users[key] = {
            "name": user.name,
            "permissions": [p.value for p in user.permissions],
            "roles": user.roles,
            "is_whitelisted": user.is_whitelisted,
            "metadata": user.metadata
        }
        self._save_users()
    
    async def get_role(self, role_name: str) -> Optional[Role]:
        """获取角色"""
        role_data = self._roles.get(role_name)
        if not role_data:
            return None
        
        return Role(
            name=role_data["name"],
            permissions={Permission(p) for p in role_data.get("permissions", [])},
            description=role_data.get("description", ""),
            parent_roles=role_data.get("parent_roles", [])
        )


class PermissionValidator:
    """
    权限验证器
    
    负责验证用户是否有权限执行特定操作
    支持角色继承、通配符权限、白名单机制
    """
    
    def __init__(self, backend: Optional[IPermissionBackend] = None):
        self.backend = backend or JsonFileBackend()
        self._whitelist: Set[str] = set()  # 白名单用户ID
        self._admin_users: Set[str] = set()  # 管理员用户ID
        self._permission_cache: Dict[str, Set[Permission]] = {}  # 权限缓存
        self._load_whitelist()
    
    def _load_whitelist(self):
        """加载白名单"""
        whitelist_file = "./data/whitelist.txt"
        if os.path.exists(whitelist_file):
            with open(whitelist_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        self._whitelist.add(line)
    
    async def _get_role_permissions(self, role: Role, visited: Optional[Set[str]] = None) -> Set[Permission]:
        """
        递归获取角色的所有权限（包括继承的父角色权限）
        
        Args:
            role: 角色对象
            visited: 已访问的角色集合（防止循环继承）
        
        Returns:
            该角色及其父角色的所有权限
        """
        if visited is None:
            visited = set()
        
        if role.name in visited:
            log_warning("PermissionValidator", f"Circular role inheritance detected: {role.name}")
            return set()
        
        visited.add(role.name)
        permissions = set(role.permissions)
        
        for parent_name in role.parent_roles:
            parent_role = await self.backend.get_role(parent_name)
            if parent_role:
                parent_permissions = await self._get_role_permissions(parent_role, visited.copy())
                permissions.update(parent_permissions)
        
        return permissions
    
    async def _get_all_user_permissions(self, user: User) -> Set[Permission]:
        """
        获取用户的所有权限（直接权限 + 角色权限 + 继承权限）
        
        Args:
            user: 用户对象
        
        Returns:
            用户的所有权限集合
        """
        cache_key = f"{user.platform}:{user.id}"
        
        all_permissions = set(user.permissions)
        
        for role_name in user.roles:
            role = await self.backend.get_role(role_name)
            if role:
                role_permissions = await self._get_role_permissions(role)
                all_permissions.update(role_permissions)
        
        return all_permissions
    
    async def validate(
        self,
        required_permissions: List[str],
        context: Any
    ) -> bool:
        """
        验证权限
        
        Args:
            required_permissions: 所需权限列表
            context: 执行上下文（包含user_id, platform等）
        
        Returns:
            是否有权限
        """
        user_id = getattr(context, 'user_id', None)
        platform = getattr(context, 'platform', None)
        
        if not user_id or not platform:
            log_warning("PermissionValidator", "Missing user_id or platform in context")
            return False
        
        # 检查白名单
        user_key = f"{platform}:{user_id}"
        if user_key in self._whitelist or user_id in self._admin_users:
            return True
        
        # 获取用户信息
        user = await self.backend.get_user(user_id, platform)
        if not user:
            # 自动创建新用户（默认角色）
            user = User(
                id=user_id,
                name=getattr(context, 'user_name', user_id),
                platform=platform,
                roles=["guest"]
            )
            await self.backend.save_user(user)
        
        # 检查管理员权限
        if Permission.ADMIN in user.permissions:
            return True
        
        # 收集用户所有权限（包括角色权限和继承权限）
        all_permissions = await self._get_all_user_permissions(user)
        
        # 检查所需权限
        for req_perm in required_permissions:
            perm = Permission(req_perm) if isinstance(req_perm, str) else req_perm
            
            # 直接权限检查
            if perm in all_permissions:
                continue
            
            # 通配符权限检查（如 file.* 匹配 file.read）
            perm_str = perm.value if isinstance(perm, Permission) else perm
            for user_perm in all_permissions:
                user_perm_str = user_perm.value if isinstance(user_perm, Permission) else user_perm
                if user_perm_str.endswith('.*'):
                    prefix = user_perm_str[:-2]
                    if perm_str.startswith(prefix):
                        break
            else:
                # 没有匹配的权限
                return False
        
        return True
    
    async def add_to_whitelist(self, user_id: str, platform: str) -> None:
        """添加用户到白名单"""
        user_key = f"{platform}:{user_id}"
        self._whitelist.add(user_key)
        
        # 持久化
        whitelist_file = "./data/whitelist.txt"
        os.makedirs(os.path.dirname(whitelist_file), exist_ok=True)
        with open(whitelist_file, 'a', encoding='utf-8') as f:
            f.write(f"{user_key}\n")
        
        log_info("PermissionValidator", f"User added to whitelist", {"user": user_key})
    
    async def grant_permission(
        self,
        user_id: str,
        platform: str,
        permission: Permission
    ) -> bool:
        """授予用户权限"""
        user = await self.backend.get_user(user_id, platform)
        if not user:
            return False
        
        user.permissions.add(permission)
        await self.backend.save_user(user)
        
        log_info("PermissionValidator", f"Permission granted", {
            "user": f"{platform}:{user_id}",
            "permission": permission.value
        })
        return True
    
    async def revoke_permission(
        self,
        user_id: str,
        platform: str,
        permission: Permission
    ) -> bool:
        """撤销用户权限"""
        user = await self.backend.get_user(user_id, platform)
        if not user:
            return False
        
        user.permissions.discard(permission)
        await self.backend.save_user(user)
        
        log_info("PermissionValidator", f"Permission revoked", {
            "user": f"{platform}:{user_id}",
            "permission": permission.value
        })
        return True
    
    def is_dangerous_command(self, command_name: str) -> bool:
        """
        判断指令是否为危险操作
        
        危险指令需要二次确认
        """
        dangerous_patterns = [
            r'shutdown|restart|reboot',
            r'delete|remove|rm\s+-rf',
            r'format|fdisk',
            r'kill\s+-9',
            r'chmod\s+777',
        ]
        
        import re
        for pattern in dangerous_patterns:
            if re.search(pattern, command_name, re.IGNORECASE):
                return True
        
        return False
