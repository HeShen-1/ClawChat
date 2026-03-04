"""
钉钉云盘服务 - 上传文件到钉钉云盘
"""

import time
import hashlib
import aiohttp
from typing import Optional, Dict, Any
from dataclasses import dataclass

from .base import BaseService
from ..utils import log_info, log_error, log_warn


@dataclass
class DingtalkDriveConfig:
    """钉钉云盘配置"""
    app_key: str
    app_secret: str
    folder_name: str = "AI日报"


class DingtalkDriveService(BaseService):
    """钉钉云盘上传服务"""
    
    name = "dingtalk_drive"
    version = "1.0.0"
    
    DINGTALK_API = "https://api.dingtalk.com"
    
    def __init__(self, config: DingtalkDriveConfig):
        super().__init__()
        self.config = config
        self._access_token: str = ""
        self._token_expiry: int = 0
    
    async def initialize(self) -> None:
        await self._refresh_access_token()
        log_info("DingtalkDriveService", "Service initialized")
    
    async def shutdown(self) -> None:
        self._access_token = ""
        log_info("DingtalkDriveService", "Service shutdown")
    
    async def _refresh_access_token(self) -> None:
        """获取企业内部应用 access_token"""
        url = f"{self.DINGTALK_API}/v1.0/oauth2/accessToken"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json={
                    "appKey": self.config.app_key,
                    "appSecret": self.config.app_secret,
                }
            ) as response:
                data = await response.json()
                
                if "accessToken" not in data:
                    raise Exception(f"Failed to get access_token: {data.get('message', 'Unknown error')}")
                
                self._access_token = data["accessToken"]
                self._token_expiry = int(time.time()) + data["expireIn"] - 300
                log_info("DingtalkDriveService", "Token refreshed", {"expires_in": data["expireIn"]})
    
    async def get_user_access_token(self, union_id: str) -> Optional[str]:
        """
        获取用户级 access_token (user_access_token)
        
        钉钉云盘的文件操作（创建文件夹、上传文件）需要用户级 token
        使用企业内部应用获取用户 token 接口
        """
        await self._ensure_valid_token()
        
        # 钉钉提供了获取应用用户 token 的接口
        # 使用企业 access_token 和用户的 unionId 获取 user_access_token
        url = f"{self.DINGTALK_API}/v1.0/oauth2/userAccessToken"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "unionId": union_id,
                    "grantType": "authorization_code"
                }
            ) as response:
                data = await response.json()
                
                if "accessToken" in data:
                    log_info("DingtalkDriveService", "Got user access token", {"expires_in": data.get("expireIn", 0)})
                    return data["accessToken"]
                
                log_warn("DingtalkDriveService", "Failed to get user access token, will use enterprise token", {"response": str(data)[:200]})
                return None
    
    async def _ensure_valid_token(self) -> str:
        """确保 token 有效"""
        if not self._access_token or time.time() >= self._token_expiry:
            await self._refresh_access_token()
        return self._access_token
    
    def _get_headers(self, user_access_token: Optional[str] = None) -> Dict[str, str]:
        """获取请求头"""
        token = user_access_token or self._access_token
        return {
            "x-acs-dingtalk-access-token": token,
            "Content-Type": "application/json",
        }

    def _is_likely_user_id(self, id_str: str) -> bool:
        """
        判断是否可能是 userId 而非 unionId
        
        钉钉 ID 格式：
        - userId: 通常是以数字开头的长字符串，如 '02643619050278973420'
        - unionId: 通常以 'z' 开头，如 'z0Hx5m1K2Nxxxxxx'
        
        Args:
            id_str: 要判断的 ID 字符串
            
        Returns:
            True 如果可能是 userId，False 如果看起来像 unionId
        """
        if not id_str:
            return False
        
        if id_str.startswith('z'):
            return False
        
        if id_str[0].isdigit():
            return True
        
        return False

    async def get_union_id_by_user_id(self, user_id: str) -> Optional[str]:
        """通过 userId 获取 unionId"""
        await self._ensure_valid_token()
        url = f"https://oapi.dingtalk.com/topapi/v2/user/get?access_token={self._access_token}"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json={"userid": user_id}
            ) as response:
                data = await response.json()

                if data.get("errcode") == 0 and "result" in data:
                    result = data["result"]
                    union_id = result.get("unionid")
                    if union_id:
                        log_info("DingtalkDriveService", "Got unionId by userId", {"userId": user_id, "unionId": union_id})
                        return union_id

                log_error("DingtalkDriveService", "Failed to get unionId by userId", {"response": str(data)[:200]})
                return None

    async def get_or_create_space(self, union_id: str, space_name: str = "AI日报空间") -> Optional[str]:
        """
        获取企业空间
        
        钉钉云盘结构：
        - 私人盘 (personal)
        - 企业盘 (org)：包含"我的文件"、"团队文件"、"群文件"等文件夹
        
        我们需要获取企业空间，然后在"我的文件"文件夹下操作
        
        注意：需要在钉钉开发者后台配置以下权限：
        - 钉盘应用文件读权限 (Drive.File.Read)
        - 钉盘应用文件写权限 (Drive.File.Write)
        """
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces"
        
        log_info("DingtalkDriveService", "Requesting spaces list", {"unionId": union_id[:10] + "..."})
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params={
                    "unionId": union_id,
                }
            ) as response:
                data = await response.json()
                
                if "spaces" not in data:
                    error_code = data.get('code', 'Unknown')
                    error_msg = data.get('message', str(data))
                    
                    log_error("DingtalkDriveService", "Failed to get spaces", {
                        "error_code": error_code,
                        "error_message": error_msg,
                        "response": str(data)[:500]
                    })
                    
                    if 'InvalidParameter' in error_code or 'PermissionDenied' in error_code or 'AccessDenied' in error_code:
                        log_error("DingtalkDriveService", "Permission or parameter error. Please check:", {
                            "1": "在钉钉开发者后台 -> 应用能力 -> 权限管理 中添加以下权限：",
                            "2": "- 钉盘应用文件读权限",
                            "3": "- 钉盘应用文件写权限", 
                            "4": "- 钉盘应用文件上传信息读权限",
                            "5": "权限范围需要设置为'全部员工'或包含当前用户"
                        })
                    
                    return None
                
                spaces = data.get("spaces", [])
                log_info("DingtalkDriveService", f"Got {len(spaces)} spaces", {
                    "space_types": [s.get("spaceType") for s in spaces]
                })
                
                for space in spaces:
                    if space.get("spaceType") == "org":
                        log_info("DingtalkDriveService", "Found org space", {"spaceId": space["spaceId"], "spaceName": space.get("spaceName")})
                        return space["spaceId"]
                
                log_error("DingtalkDriveService", "No org space found for user", {"unionId": union_id[:10] + "...", "available_types": [s.get("spaceType") for s in spaces]})
                return None
    
    async def get_my_files_folder(self, space_id: str, union_id: str, user_access_token: Optional[str] = None) -> Optional[str]:
        """
        获取企业空间下的"我的文件"文件夹 ID
        
        钉钉企业空间包含：
        - 我的文件
        - 团队文件
        - 群文件
        
        我们需要在"我的文件"文件夹下创建 AI日报 文件夹
        """
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(user_access_token),
                params={
                    "unionId": union_id,
                    "parentId": "0",
                    "pageSize": 50
                }
            ) as response:
                data = await response.json()
                
                if "files" not in data:
                    log_error("DingtalkDriveService", "Failed to get root files", {"response": str(data)[:200]})
                    return None
                
                for f in data.get("files", []):
                    if f.get("fileType") == "FOLDER" and f.get("name") == "我的文件":
                        log_info("DingtalkDriveService", "Found '我的文件' folder", {"fileId": f.get("fileId")})
                        return f.get("fileId")
                
                log_warn("DingtalkDriveService", "'我的文件' folder not found, will use root folder")
                return "0"
    
    async def create_space(self, union_id: str, space_name: str) -> Optional[str]:
        """创建企业空间"""
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "name": space_name,
                    "unionId": union_id
                }
            ) as response:
                data = await response.json()
                
                if "spaceId" not in data:
                    log_error("DingtalkDriveService", "Failed to create space", {"response": str(data)[:200]})
                    return None
                
                log_info("DingtalkDriveService", "Space created", {"spaceId": data["spaceId"], "spaceName": data.get("spaceName")})
                return data["spaceId"]
    
    async def find_folder_by_name(self, space_id: str, parent_id: str, folder_name: str, union_id: str, user_access_token: Optional[str] = None) -> Optional[str]:
        """查找文件夹"""
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(user_access_token),
                params={
                    "unionId": union_id,
                    "parentId": parent_id,
                    "pageSize": 50
                }
            ) as response:
                data = await response.json()
                
                if "files" not in data:
                    return None
                
                for f in data.get("files", []):
                    if f.get("fileType") == "FOLDER" and f.get("name") == folder_name:
                        log_info("DingtalkDriveService", "Found existing folder", {"name": folder_name, "fileId": f.get("fileId")})
                        return f.get("fileId")
                
                return None
    
    async def create_folder(self, space_id: str, parent_id: str, folder_name: str, union_id: str, user_access_token: Optional[str] = None) -> Optional[str]:
        """创建文件夹"""
        await self._ensure_valid_token()
        
        # 钉钉云盘创建文件夹 API
        # 注意：此 API 需要 Drive.File.Write 权限
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files"
        
        # 请求体
        payload = {
            "unionId": union_id,
            "parentId": parent_id,
            "name": folder_name,
            "fileType": "FOLDER"
        }
        
        log_info("DingtalkDriveService", "Creating folder", {"space_id": space_id, "parent_id": parent_id, "name": folder_name, "unionId": union_id[:10] + "...", "using_user_token": user_access_token is not None})
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(user_access_token),
                json=payload
            ) as response:
                data = await response.json()
                
                if "fileId" not in data:
                    error_code = data.get('code', 'Unknown')
                    error_msg = data.get('message', str(data))
                    log_error("DingtalkDriveService", "Failed to create folder", {
                        "error_code": error_code,
                        "error_message": error_msg,
                        "response": str(data)[:500]
                    })
                    
                    # 如果是权限错误，给出明确的提示
                    if 'AccessDenied' in error_code or 'PermissionDenied' in error_code:
                        log_error("DingtalkDriveService", "Permission denied. Please check:", {
                            "1": "Drive.File.Write permission is granted in Dingtalk Developer Console",
                            "2": "The permission has been authorized to the user",
                            "3": "The app is published and approved"
                        })
                    
                    return None
                
                log_info("DingtalkDriveService", "Folder created", {"name": folder_name, "fileId": data["fileId"]})
                return data["fileId"]
    
    async def ensure_folder_exists(self, space_id: str, parent_id: str, folder_name: str, union_id: str, user_access_token: Optional[str] = None) -> Optional[str]:
        """确保文件夹存在，不存在则创建"""
        existing = await self.find_folder_by_name(space_id, parent_id, folder_name, union_id, user_access_token)
        if existing:
            return existing
        
        return await self.create_folder(space_id, parent_id, folder_name, union_id, user_access_token)
    
    async def get_upload_info(self, space_id: str, parent_id: str, file_name: str, file_size: int, union_id: str, user_access_token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """获取文件上传凭证"""
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files/{parent_id}/uploadInfos"
        
        md5 = hashlib.md5(file_name.encode()).hexdigest()
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(user_access_token),
                params={
                    "unionId": union_id,
                    "fileName": file_name,
                    "fileSize": str(file_size),
                    "md5": md5
                }
            ) as response:
                data = await response.json()
                
                if "stsUploadInfo" not in data:
                    log_error("DingtalkDriveService", "Failed to get upload info", {"response": str(data)[:200]})
                    return None
                
                log_info("DingtalkDriveService", "Upload info obtained", {"fileName": file_name})
                return data
    
    async def upload_to_oss(self, upload_info: Dict[str, Any], content: bytes) -> bool:
        """上传文件到 OSS"""
        try:
            import oss2
            
            sts = upload_info["stsUploadInfo"]
            endpoint = sts["endPoint"]
            bucket = sts["bucket"]
            access_key_id = sts["accessKeyId"]
            access_key_secret = sts["accessKeySecret"]
            security_token = sts["accessToken"]
            object_key = sts["mediaId"]
            
            auth = oss2.StsAuth(access_key_id, access_key_secret, security_token)
            bucket_obj = oss2.Bucket(auth, endpoint, bucket)
            bucket_obj.put_object(object_key, content)
            
            log_info("DingtalkDriveService", "File uploaded to OSS", {"objectKey": object_key})
            return True
        except ImportError:
            log_error("DingtalkDriveService", "oss2 package not installed, using HTTP upload")
            return await self._upload_to_oss_http(upload_info, content)
        except Exception as e:
            log_error("DingtalkDriveService", "Failed to upload to OSS", {"error": str(e)})
            return False
    
    async def _upload_to_oss_http(self, upload_info: Dict[str, Any], content: bytes) -> bool:
        """使用 HTTP 上传文件到 OSS（备选方案）"""
        import base64
        
        sts = upload_info["stsUploadInfo"]
        endpoint = sts["endPoint"]
        bucket = sts["bucket"]
        access_key_id = sts["accessKeyId"]
        access_key_secret = sts["accessKeySecret"]
        security_token = sts["accessToken"]
        object_key = sts["mediaId"]
        
        url = f"https://{bucket}.{endpoint}/{object_key}"
        
        headers = {
            "Authorization": f"OSS {access_key_id}:{access_key_secret}",
            "x-oss-security-token": security_token,
            "Content-Type": "text/markdown; charset=utf-8",
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.put(url, data=content, headers=headers) as response:
                if response.status in (200, 201):
                    log_info("DingtalkDriveService", "File uploaded to OSS via HTTP", {"objectKey": object_key})
                    return True
                else:
                    text = await response.text()
                    log_error("DingtalkDriveService", "HTTP upload failed", {"status": response.status, "response": text[:200]})
                    return False
    
    async def add_file_record(self, space_id: str, parent_id: str, upload_info: Dict[str, Any], file_name: str, union_id: str, user_access_token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """添加文件记录"""
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(user_access_token),
                json={
                    "unionId": union_id,
                    "parentId": parent_id,
                    "name": file_name,
                    "fileType": "FILE",
                    "mediaId": upload_info["stsUploadInfo"]["mediaId"]
                }
            ) as response:
                data = await response.json()
                
                if "fileId" not in data:
                    log_error("DingtalkDriveService", "Failed to add file record", {"response": str(data)[:200]})
                    return None
                
                log_info("DingtalkDriveService", "File record added", {"fileName": file_name, "fileId": data["fileId"]})
                return data
    
    async def get_share_url(self, file_id: str, union_id: str, user_access_token: Optional[str] = None) -> Optional[str]:
        """获取文件分享链接"""
        await self._ensure_valid_token()
        url = f"{self.DINGTALK_API}/v1.0/drive/files/{file_id}/shareLinks"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(user_access_token),
                json={"unionId": union_id}
            ) as response:
                data = await response.json()
                
                share_url = data.get("shareUrl")
                if share_url:
                    log_info("DingtalkDriveService", "Share URL generated", {"fileId": file_id})
                return share_url
    
    async def upload_to_my_files(
        self,
        content: str,
        file_name: str,
        union_id: str,
        folder_name: str = None
    ) -> Dict[str, Any]:
        """
        上传文件到钉盘企业空间的"我的文件"文件夹

        Args:
            content: 文件内容（文本）
            file_name: 文件名
            union_id: 用户 unionId，如果传入的是 userId 会自动转换
            folder_name: 文件夹名称，默认使用配置中的文件夹名

        Returns:
            {
                "success": bool,
                "file_id": str,
                "file_name": str,
                "share_url": str,
                "error": str (if failed)
            }
        """
        try:
            folder_name = folder_name or self.config.folder_name

            actual_union_id = union_id
            if self._is_likely_user_id(union_id):
                converted_union_id = await self.get_union_id_by_user_id(union_id)
                if converted_union_id:
                    actual_union_id = converted_union_id
                else:
                    log_warn("DingtalkDriveService", "Failed to convert userId to unionId, using original", {"union_id": union_id})

            space_id = await self.get_or_create_space(actual_union_id, folder_name)
            if not space_id:
                return {"success": False, "error": "无法获取企业空间，请确保用户已加入企业"}

            my_files_folder_id = await self.get_my_files_folder(space_id, actual_union_id)
            if not my_files_folder_id:
                return {"success": False, "error": "无法获取'我的文件'文件夹"}

            target_folder_id = await self.ensure_folder_exists(space_id, my_files_folder_id, folder_name, actual_union_id, None)
            if not target_folder_id:
                return {"success": False, "error": f"无法创建或找到文件夹: {folder_name}"}

            content_bytes = content.encode('utf-8')
            file_size = len(content_bytes)

            upload_info = await self.get_upload_info(space_id, target_folder_id, file_name, file_size, actual_union_id, None)
            if not upload_info:
                return {"success": False, "error": "无法获取上传凭证"}

            upload_success = await self.upload_to_oss(upload_info, content_bytes)
            if not upload_success:
                return {"success": False, "error": "上传文件到 OSS 失败"}

            file_record = await self.add_file_record(space_id, target_folder_id, upload_info, file_name, actual_union_id, None)
            if not file_record:
                return {"success": False, "error": "添加文件记录失败"}

            share_url = await self.get_share_url(file_record["fileId"], actual_union_id, None)
            
            log_info("DingtalkDriveService", "File uploaded successfully", {
                "file_name": file_name,
                "folder_name": folder_name,
                "file_id": file_record["fileId"],
                "share_url": share_url or ""
            })
            
            return {
                "success": True,
                "file_id": file_record["fileId"],
                "file_name": file_name,
                "share_url": share_url or "",
                "folder_name": folder_name
            }
            
        except Exception as e:
            log_error("DingtalkDriveService", "Upload failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
