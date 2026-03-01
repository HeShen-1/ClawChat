"""
飞书云盘服务 - 上传文件到飞书云盘
"""

import os
import aiohttp
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass

from .base import BaseService
from ..utils import log_info, log_error


@dataclass
class FeishuDriveConfig:
    """飞书云盘配置"""
    app_id: str
    app_secret: str
    domain: str = "feishu"


class FeishuDriveService(BaseService):
    """飞书云盘上传服务"""
    
    name = "feishu_drive"
    version = "1.0.0"
    
    FEISHU_API = "https://open.feishu.cn/open-apis"
    LARK_API = "https://open.larksuite.com/open-apis"
    
    def __init__(self, config: FeishuDriveConfig):
        super().__init__()
        self.config = config
        self.base_url = self.FEISHU_API if config.domain == "feishu" else self.LARK_API
        self._tenant_access_token: str = ""
        self._token_expiry: int = 0
    
    async def initialize(self) -> None:
        await self._refresh_tenant_access_token()
        log_info("FeishuDriveService", "Service initialized")
    
    async def shutdown(self) -> None:
        self._tenant_access_token = ""
        log_info("FeishuDriveService", "Service shutdown")
    
    async def _refresh_tenant_access_token(self) -> None:
        """获取 tenant_access_token"""
        url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json={
                    "app_id": self.config.app_id,
                    "app_secret": self.config.app_secret,
                }
            ) as response:
                data = await response.json()
                
                if data.get("code") != 0:
                    raise Exception(f"Failed to get tenant_access_token: {data.get('msg')}")
                
                self._tenant_access_token = data["tenant_access_token"]
                self._token_expiry = data["expire"]
                log_info("FeishuDriveService", "Token refreshed", {"expires_in": data["expire"]})
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        return {
            "Authorization": f"Bearer {self._tenant_access_token}",
        }
    
    async def get_root_folder(self) -> Optional[str]:
        """获取云空间根目录"""
        url = f"{self.base_url}/drive/explorer/v2/root_folder/meta"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._get_headers()) as response:
                data = await response.json()
                
                if data.get("code") != 0:
                    log_error("FeishuDriveService", "Failed to get root folder", {"msg": data.get("msg")})
                    return None
                
                return data.get("data", {}).get("token")
    
    async def create_folder(self, name: str, parent_token: str = "") -> Optional[str]:
        """创建文件夹"""
        url = f"{self.base_url}/drive/v1/files/create_folder"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers={**self._get_headers(), "Content-Type": "application/json"},
                json={
                    "folder_token": parent_token,
                    "name": name,
                }
            ) as response:
                data = await response.json()
                
                if data.get("code") != 0:
                    if data.get("code") == 1061044:
                        log_info("FeishuDriveService", "Folder already exists, finding it", {"name": name})
                        existing = await self.find_folder_by_name(name, parent_token)
                        if existing:
                            return existing
                    
                    log_error("FeishuDriveService", "Failed to create folder", {
                        "code": data.get("code"),
                        "msg": data.get("msg")
                    })
                    return None
                
                token = data.get("data", {}).get("token")
                log_info("FeishuDriveService", "Folder created", {"name": name, "token": token})
                return token
    
    async def find_folder_by_name(self, name: str, parent_token: str = "") -> Optional[str]:
        """查找文件夹"""
        url = f"{self.base_url}/drive/v1/files"
        params = {"page_size": 50}
        
        if parent_token:
            params["folder_token"] = parent_token
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._get_headers(), params=params) as response:
                data = await response.json()
                
                if data.get("code") != 0:
                    log_error("FeishuDriveService", "Failed to list files", {"msg": data.get("msg")})
                    return None
                
                files = data.get("data", {}).get("files", [])
                for f in files:
                    if f.get("type") == "folder" and f.get("name") == name:
                        log_info("FeishuDriveService", "Found existing folder", {"name": name, "token": f.get("token")})
                        return f.get("token")
                
                return None
    
    async def ensure_folder_exists(self, folder_name: str, parent_token: str = "") -> Optional[str]:
        """确保文件夹存在，不存在则创建"""
        existing = await self.find_folder_by_name(folder_name, parent_token)
        if existing:
            return existing
        
        return await self.create_folder(folder_name, parent_token)
    
    async def add_permission(self, token: str, member_id: str, member_type: str = "openid", perm: str = "full_access", token_type: str = "folder") -> bool:
        """添加权限
        
        Args:
            token: 文件/文件夹token
            member_id: 成员ID (openid/union_id/user_id)
            member_type: 成员类型 (openid/union_id/user_id)
            perm: 权限类型 (view/edit/full_access)
            token_type: token类型 (folder/file)
        
        Returns:
            成功返回True，失败返回False
        """
        url = f"{self.base_url}/drive/v1/permissions/{token}/members"
        params = {
            "need_notification": "true",
            "type": token_type
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                params=params,
                headers={**self._get_headers(), "Content-Type": "application/json"},
                json={
                    "member_id": member_id,
                    "member_type": member_type,
                    "perm": perm,
                    "type": "user"
                }
            ) as response:
                data = await response.json()
                
                if data.get("code") != 0:
                    log_error("FeishuDriveService", "Failed to add permission", {
                        "code": data.get("code"),
                        "msg": data.get("msg"),
                        "token": token,
                        "member_id": member_id
                    })
                    return False
                
                log_info("FeishuDriveService", "Permission added", {
                    "token": token,
                    "member_id": member_id,
                    "perm": perm
                })
                return True
    
    async def upload_file(
        self, 
        file_path: str, 
        parent_token: str,
        file_name: Optional[str] = None
    ) -> Optional[str]:
        """上传文件到云盘"""
        path = Path(file_path)
        if not path.exists():
            log_error("FeishuDriveService", "File not found", {"path": file_path})
            return None
        
        file_name = file_name or path.name
        file_size = path.stat().st_size
        
        if file_size > 20 * 1024 * 1024:
            log_error("FeishuDriveService", "File too large, max 20MB", {"size": file_size})
            return None
        
        url = f"{self.base_url}/drive/v1/files/upload_all"
        
        async with aiohttp.ClientSession() as session:
            with open(file_path, 'rb') as f:
                form = aiohttp.FormData()
                form.add_field('file_name', file_name)
                form.add_field('parent_type', 'explorer')
                form.add_field('parent_node', parent_token)
                form.add_field('size', str(file_size))
                form.add_field('file', f, filename=file_name)
                
                async with session.post(url, headers=self._get_headers(), data=form) as response:
                    data = await response.json()
                    
                    if data.get("code") != 0:
                        log_error("FeishuDriveService", "Failed to upload file", {
                            "code": data.get("code"),
                            "msg": data.get("msg")
                        })
                        return None
                    
                    file_token = data.get("data", {}).get("file", {}).get("token")
                    log_info("FeishuDriveService", "File uploaded", {
                        "file_name": file_name,
                        "file_token": file_token
                    })
                    return file_token
    
    async def upload_content(
        self,
        content: str,
        file_name: str,
        parent_token: str
    ) -> Optional[str]:
        """上传文本内容到云盘"""
        content_bytes = content.encode('utf-8')
        file_size = len(content_bytes)
        
        if file_size > 20 * 1024 * 1024:
            log_error("FeishuDriveService", "Content too large, max 20MB", {"size": file_size})
            return None
        
        url = f"{self.base_url}/drive/v1/files/upload_all"
        
        async with aiohttp.ClientSession() as session:
            form = aiohttp.FormData()
            form.add_field('file_name', file_name)
            form.add_field('parent_type', 'explorer')
            form.add_field('parent_node', parent_token)
            form.add_field('size', str(file_size))
            form.add_field('file', content_bytes, filename=file_name, content_type='text/markdown')
            
            async with session.post(url, headers=self._get_headers(), data=form) as response:
                data = await response.json()
                
                log_info("FeishuDriveService", "Upload API response", {
                    "code": data.get("code"),
                    "msg": data.get("msg"),
                    "data": str(data.get("data"))[:500]
                })
                
                if data.get("code") != 0:
                    log_error("FeishuDriveService", "Failed to upload content", {
                        "code": data.get("code"),
                        "msg": data.get("msg")
                    })
                    return None
                
                file_token = data.get("data", {}).get("file_token")
                log_info("FeishuDriveService", "Content uploaded", {
                    "file_name": file_name,
                    "file_token": file_token
                })
                return file_token
    
    async def upload_to_folder_path(
        self,
        content: str,
        file_name: str,
        folder_path: str = "我的文件夹/AI日报",
        permission_user_id: str = ""
    ) -> Optional[str]:
        """上传内容到指定路径的文件夹
        
        Args:
            content: 文件内容
            file_name: 文件名
            folder_path: 文件夹路径，如 "我的文件夹/AI日报"
            permission_user_id: 需要授权的用户ID (openid)
        
        Returns:
            上传成功返回 file_token，失败返回 None
        """
        root_token = await self.get_root_folder()
        if not root_token:
            log_error("FeishuDriveService", "Failed to get root folder")
            return None
        
        current_parent = root_token
        folder_parts = folder_path.split("/")
        folder_tokens = []
        
        for folder_name in folder_parts:
            folder_name = folder_name.strip()
            if not folder_name:
                continue
            
            folder_token = await self.ensure_folder_exists(folder_name, current_parent)
            if not folder_token:
                log_error("FeishuDriveService", f"Failed to ensure folder exists: {folder_name}")
                return None
            
            folder_tokens.append((folder_name, folder_token))
            current_parent = folder_token
        
        file_token = await self.upload_content(content, file_name, current_parent)
        
        if file_token and permission_user_id:
            await self.add_permission(file_token, permission_user_id, "openid", "full_access", "file")
            for folder_name, folder_token in folder_tokens:
                await self.add_permission(folder_token, permission_user_id, "openid", "full_access", "folder")
        
        return file_token


__all__ = ["FeishuDriveService", "FeishuDriveConfig"]
