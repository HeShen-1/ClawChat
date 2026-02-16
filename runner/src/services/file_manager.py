"""
文件管理服务 - 实现PC端文件管理功能
包括：文件列表、下载、上传、删除、创建目录等
"""

import os
import shutil
import aiohttp
import aiofiles
from pathlib import Path
from typing import List, Optional, Dict, Any, AsyncGenerator
from dataclasses import dataclass
from datetime import datetime

from .base import BaseService
from ..utils import log_info, log_error


@dataclass
class FileInfo:
    """文件信息"""
    name: str
    path: str
    size: int
    is_dir: bool
    modified_time: datetime
    extension: Optional[str] = None


@dataclass
class DirectoryInfo:
    """目录信息"""
    path: str
    name: str
    total_size: int
    file_count: int
    dir_count: int


class FileManagerService(BaseService):
    """
    文件管理服务
    
    功能：
    - 浏览文件目录
    - 下载文件到本地
    - 删除文件/目录
    - 创建目录
    - 文件搜索
    """
    
    name = "file_manager"
    version = "1.0.0"
    
    def __init__(self, allowed_paths: Optional[List[str]] = None, download_dir: str = "./downloads"):
        super().__init__()
        # 允许访问的路径列表，为空表示只允许访问下载目录
        self._allowed_paths = set(allowed_paths) if allowed_paths else set()
        self._download_dir = Path(download_dir)
        self._download_dir.mkdir(exist_ok=True)
        
        # 默认允许下载目录
        self._allowed_paths.add(str(self._download_dir.absolute()))
        
        # 危险路径黑名单
        self._blocked_paths = [
            "/etc", "/usr", "/bin", "/sbin", "/lib", "/lib64",
            "C:\\Windows", "C:\\Program Files", "C:\\ProgramData",
        ]
    
    async def initialize(self) -> None:
        """初始化服务"""
        log_info("FileManagerService", "Service initialized", {
            "download_dir": str(self._download_dir),
            "allowed_paths": list(self._allowed_paths)
        })
    
    async def shutdown(self) -> None:
        """关闭服务"""
        log_info("FileManagerService", "Service shutdown")
    
    def _resolve_path_safely(self, path: str) -> Optional[str]:
        """
        安全解析路径，解析符号链接并返回真实路径
        
        Returns:
            真实路径，如果解析失败返回None
        """
        try:
            abs_path = os.path.abspath(path)
            real_path = os.path.realpath(abs_path)
            return real_path
        except (OSError, ValueError):
            return None
    
    def _is_path_allowed(self, path: str) -> bool:
        """
        检查路径是否允许访问
        
        安全措施：
        1. 解析符号链接，防止通过符号链接绕过限制
        2. 检查黑名单
        3. 检查白名单（如果白名单为空，则允许所有非黑名单路径）
        """
        real_path = self._resolve_path_safely(path)
        if real_path is None:
            return False
        
        real_path_lower = real_path.lower()
        
        # 检查黑名单
        for blocked in self._blocked_paths:
            blocked_real = self._resolve_path_safely(blocked)
            if blocked_real and real_path_lower.startswith(blocked_real.lower()):
                return False
            if real_path_lower.startswith(blocked.lower()):
                return False
        
        # 如果白名单为空，允许所有非黑名单路径
        if not self._allowed_paths:
            return True
        
        # 检查白名单
        for allowed in self._allowed_paths:
            allowed_real = self._resolve_path_safely(allowed)
            if allowed_real:
                if real_path.startswith(allowed_real):
                    return True
            if real_path.startswith(os.path.abspath(allowed)):
                return True
        
        return False
    
    def _safe_path(self, path: str) -> Optional[Path]:
        """
        获取安全路径，如果不允许访问返回None
        
        安全措施：
        1. 解析符号链接
        2. 验证路径权限
        3. 防止路径遍历攻击
        """
        real_path = self._resolve_path_safely(path)
        if real_path is None:
            return None
        
        if not self._is_path_allowed(real_path):
            return None
        
        return Path(real_path)
    
    # ==================== 文件浏览功能 ====================
    
    async def list_directory(self, path: str = ".") -> str:
        """
        列出目录内容
        
        Args:
            path: 目录路径
        """
        safe_path = self._safe_path(path)
        if not safe_path:
            return "无权访问此目录"
        
        try:
            if not safe_path.exists():
                return f"目录不存在: {path}"
            
            if not safe_path.is_dir():
                return f"不是目录: {path}"
            
            items = []
            for item in safe_path.iterdir():
                try:
                    stat = item.stat()
                    info = FileInfo(
                        name=item.name,
                        path=str(item.absolute()),
                        size=stat.st_size,
                        is_dir=item.is_dir(),
                        modified_time=datetime.fromtimestamp(stat.st_mtime),
                        extension=item.suffix if not item.is_dir() else None
                    )
                    items.append(info)
                except (OSError, PermissionError):
                    continue
            
            # 排序：目录在前，文件在后，按名称排序
            items.sort(key=lambda x: (not x.is_dir, x.name.lower()))
            
            return self._format_directory_listing(path, items)
            
        except Exception as e:
            log_error("FileManagerService", f"Failed to list directory: {e}")
            return f"读取目录失败: {str(e)}"
    
    def _format_directory_listing(self, path: str, items: List[FileInfo]) -> str:
        """格式化目录列表"""
        lines = [f"目录: {path}", ""]
        
        if not items:
            lines.append("(空目录)")
            return "\n".join(lines)
        
        # 目录
        dirs = [item for item in items if item.is_dir]
        if dirs:
            lines.append(f"文件夹 ({len(dirs)}个):")
            for item in dirs:
                time_str = item.modified_time.strftime("%Y-%m-%d %H:%M")
                lines.append(f"  📁 {item.name:30} {time_str}")
            lines.append("")
        
        # 文件
        files = [item for item in items if not item.is_dir]
        if files:
            lines.append(f"文件 ({len(files)}个):")
            for item in files:
                size_str = self._format_size(item.size)
                time_str = item.modified_time.strftime("%Y-%m-%d %H:%M")
                lines.append(f"  📄 {item.name:30} {size_str:>10} {time_str}")
        
        return "\n".join(lines)
    
    def _format_size(self, size: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"
    
    # ==================== 文件下载功能 ====================
    
    async def download_file(self, url: str, filename: Optional[str] = None) -> str:
        """
        从URL下载文件
        
        Args:
            url: 文件URL
            filename: 保存文件名，None时从URL提取
        """
        try:
            # 提取文件名
            if not filename:
                from urllib.parse import urlparse, unquote
                parsed = urlparse(url)
                filename = unquote(os.path.basename(parsed.path)) or "download"
            
            # 确保文件名安全
            filename = self._sanitize_filename(filename)
            filepath = self._download_dir / filename
            
            # 如果文件已存在，添加序号
            counter = 1
            original_path = filepath
            while filepath.exists():
                stem = original_path.stem
                suffix = original_path.suffix
                filepath = original_path.parent / f"{stem}_{counter}{suffix}"
                counter += 1
            
            log_info("FileManagerService", f"Downloading: {url} -> {filepath}")
            
            # 下载文件
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=300)) as response:
                    if response.status != 200:
                        return f"下载失败: HTTP {response.status}"
                    
                    total_size = int(response.headers.get('content-length', 0))
                    downloaded = 0
                    
                    async with aiofiles.open(filepath, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            await f.write(chunk)
                            downloaded += len(chunk)
            
            file_size = filepath.stat().st_size
            log_info("FileManagerService", f"Download complete: {filepath}", {
                "size": file_size
            })
            
            return f"下载完成: {filepath.name}\n大小: {self._format_size(file_size)}\n路径: {filepath.absolute()}"
            
        except Exception as e:
            log_error("FileManagerService", f"Download failed: {e}")
            return f"下载失败: {str(e)}"
    
    def _sanitize_filename(self, filename: str) -> str:
        """清理文件名，移除非法字符"""
        # 移除或替换非法字符
        illegal_chars = '<>:"/\\|?*'
        for char in illegal_chars:
            filename = filename.replace(char, '_')
        
        # 限制长度
        if len(filename) > 200:
            name, ext = os.path.splitext(filename)
            filename = name[:200 - len(ext)] + ext
        
        return filename.strip()
    
    # ==================== 文件删除功能 ====================
    
    async def delete_file(self, path: str) -> str:
        """
        删除文件或目录
        
        Args:
            path: 文件或目录路径
        """
        safe_path = self._safe_path(path)
        if not safe_path:
            return "无权删除此路径"
        
        try:
            if not safe_path.exists():
                return f"路径不存在: {path}"
            
            if safe_path.is_dir():
                shutil.rmtree(safe_path)
                log_info("FileManagerService", f"Directory deleted: {safe_path}")
                return f"目录已删除: {path}"
            else:
                safe_path.unlink()
                log_info("FileManagerService", f"File deleted: {safe_path}")
                return f"文件已删除: {path}"
                
        except Exception as e:
            log_error("FileManagerService", f"Delete failed: {e}")
            return f"删除失败: {str(e)}"
    
    # ==================== 目录创建功能 ====================
    
    async def create_directory(self, path: str) -> str:
        """
        创建目录
        
        Args:
            path: 目录路径
        """
        safe_path = self._safe_path(path)
        if not safe_path:
            return "无权在此位置创建目录"
        
        try:
            safe_path.mkdir(parents=True, exist_ok=True)
            log_info("FileManagerService", f"Directory created: {safe_path}")
            return f"目录已创建: {path}"
        except Exception as e:
            log_error("FileManagerService", f"Create directory failed: {e}")
            return f"创建目录失败: {str(e)}"
    
    # ==================== 文件搜索功能 ====================
    
    async def search_files(self, pattern: str, path: str = ".", max_results: int = 20) -> str:
        """
        搜索文件
        
        Args:
            pattern: 搜索模式（支持通配符）
            path: 搜索起始路径
            max_results: 最大结果数
        """
        safe_path = self._safe_path(path)
        if not safe_path:
            return "无权搜索此目录"
        
        try:
            import fnmatch
            
            matches = []
            for root, dirs, files in os.walk(safe_path):
                # 检查是否超出允许路径
                if not self._is_path_allowed(root):
                    dirs[:] = []  # 停止深入
                    continue
                
                for filename in files:
                    if fnmatch.fnmatch(filename.lower(), pattern.lower()):
                        full_path = os.path.join(root, filename)
                        matches.append(full_path)
                        if len(matches) >= max_results:
                            break
                
                if len(matches) >= max_results:
                    break
            
            if not matches:
                return f"未找到匹配 '{pattern}' 的文件"
            
            lines = [f"搜索结果 ({len(matches)}个):", ""]
            for match in matches[:max_results]:
                lines.append(f"  {match}")
            
            if len(matches) > max_results:
                lines.append(f"\n... 还有 {len(matches) - max_results} 个结果")
            
            return "\n".join(lines)
            
        except Exception as e:
            log_error("FileManagerService", f"Search failed: {e}")
            return f"搜索失败: {str(e)}"
    
    # ==================== 文件信息功能 ====================
    
    async def get_file_info(self, path: str) -> str:
        """
        获取文件详细信息
        
        Args:
            path: 文件路径
        """
        safe_path = self._safe_path(path)
        if not safe_path:
            return "无权访问此文件"
        
        try:
            if not safe_path.exists():
                return f"文件不存在: {path}"
            
            stat = safe_path.stat()
            
            lines = [
                f"文件信息: {safe_path.name}",
                f"  完整路径: {safe_path.absolute()}",
                f"  类型: {'目录' if safe_path.is_dir() else '文件'}",
                f"  大小: {self._format_size(stat.st_size)}",
                f"  创建时间: {datetime.fromtimestamp(stat.st_ctime).strftime('%Y-%m-%d %H:%M:%S')}",
                f"  修改时间: {datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')}",
                f"  访问时间: {datetime.fromtimestamp(stat.st_atime).strftime('%Y-%m-%d %H:%M:%S')}",
            ]
            
            if safe_path.is_file():
                lines.append(f"  扩展名: {safe_path.suffix or '无'}")
            
            return "\n".join(lines)
            
        except Exception as e:
            log_error("FileManagerService", f"Get file info failed: {e}")
            return f"获取文件信息失败: {str(e)}"
    
    # ==================== 获取下载目录 ====================
    
    def get_download_path(self) -> str:
        """获取下载目录路径"""
        return str(self._download_dir.absolute())
