"""
系统控制服务 - 实现PC端系统控制功能
包括：锁屏、关机、重启、音量控制、截图等
"""

import os
import platform
import subprocess
import asyncio
from dataclasses import dataclass
from typing import Optional, Dict, Any, Callable
from datetime import datetime
from pathlib import Path

from .base import BaseService
from ..utils import log_info, log_error


@dataclass
class SystemInfo:
    """系统信息"""
    platform: str
    platform_version: str
    processor: str
    hostname: str
    username: str
    boot_time: Optional[datetime] = None


@dataclass
class VolumeInfo:
    """音量信息"""
    level: int  # 0-100
    is_muted: bool


class SystemControlService(BaseService):
    """
    系统控制服务
    
    功能：
    - 锁屏
    - 关机/重启
    - 音量控制
    - 系统信息查询
    """
    
    name = "system_control"
    version = "1.0.0"
    
    def __init__(self):
        super().__init__()
        self._platform = platform.system().lower()
        self._screenshot_dir = None
        self._preferred_screenshot_dir = Path(r"E:\桌面\pic\ClawChat")
    
    async def initialize(self) -> None:
        """初始化服务"""
        log_info("SystemControlService", "Service initialized", {"platform": self._platform})
    
    async def shutdown(self) -> None:
        """关闭服务"""
        log_info("SystemControlService", "Service shutdown")
    
    # ==================== 锁屏功能 ====================
    
    async def lock_screen(self) -> str:
        r"""
        锁定屏幕
        
        Windows: 使用 rundll32.exe user32.dll,LockWorkStation
        macOS: 使用 /System/Library/CoreServices/Menu\ Extras/User.menu/Contents/Resources/CGSession -suspend
        Linux: 使用 gnome-screensaver-command 或 xscreensaver-command
        """
        try:
            if self._platform == "windows":
                subprocess.run(
                    ["rundll32.exe", "user32.dll,LockWorkStation"],
                    check=True,
                    capture_output=True
                )
            elif self._platform == "darwin":
                subprocess.run(
                    ["/System/Library/CoreServices/Menu Extras/User.menu/Contents/Resources/CGSession", "-suspend"],
                    check=True,
                    capture_output=True
                )
            elif self._platform == "linux":
                # 尝试多种锁屏方式
                commands = [
                    ["gnome-screensaver-command", "-l"],
                    ["xscreensaver-command", "-lock"],
                    ["loginctl", "lock-session"],
                    ["i3lock"],
                ]
                for cmd in commands:
                    try:
                        subprocess.run(cmd, check=True, capture_output=True)
                        break
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        continue
            else:
                return f"不支持的平台: {self._platform}"
            
            log_info("SystemControlService", "Screen locked")
            return "屏幕已锁定"
            
        except Exception as e:
            log_error("SystemControlService", f"Failed to lock screen: {e}")
            return f"锁屏失败: {str(e)}"
    
    # ==================== 关机/重启功能 ====================
    
    async def shutdown(self, delay: int = 0) -> str:
        """
        关机
        
        Args:
            delay: 延迟秒数
        """
        try:
            if delay > 0:
                await asyncio.sleep(delay)
            
            if self._platform == "windows":
                subprocess.run(
                    ["shutdown", "/s", "/t", "0"],
                    check=True,
                    capture_output=True
                )
            elif self._platform in ["darwin", "linux"]:
                subprocess.run(
                    ["shutdown", "-h", "now"],
                    check=True,
                    capture_output=True
                )
            else:
                return f"不支持的平台: {self._platform}"
            
            log_info("SystemControlService", "System shutdown initiated")
            return "系统正在关机..."
            
        except Exception as e:
            log_error("SystemControlService", f"Failed to shutdown: {e}")
            return f"关机失败: {str(e)}"
    
    async def restart(self, delay: int = 0) -> str:
        """
        重启系统
        
        Args:
            delay: 延迟秒数
        """
        try:
            if delay > 0:
                await asyncio.sleep(delay)
            
            if self._platform == "windows":
                subprocess.run(
                    ["shutdown", "/r", "/t", "0"],
                    check=True,
                    capture_output=True
                )
            elif self._platform in ["darwin", "linux"]:
                subprocess.run(
                    ["shutdown", "-r", "now"],
                    check=True,
                    capture_output=True
                )
            else:
                return f"不支持的平台: {self._platform}"
            
            log_info("SystemControlService", "System restart initiated")
            return "系统正在重启..."
            
        except Exception as e:
            log_error("SystemControlService", f"Failed to restart: {e}")
            return f"重启失败: {str(e)}"
    
    async def abort_shutdown(self) -> str:
        """取消关机/重启"""
        try:
            if self._platform == "windows":
                subprocess.run(
                    ["shutdown", "/a"],
                    check=True,
                    capture_output=True
                )
            elif self._platform in ["darwin", "linux"]:
                subprocess.run(
                    ["shutdown", "-c"],
                    check=True,
                    capture_output=True
                )
            else:
                return f"不支持的平台: {self._platform}"
            
            log_info("SystemControlService", "Shutdown aborted")
            return "已取消关机/重启"
            
        except Exception as e:
            log_error("SystemControlService", f"Failed to abort shutdown: {e}")
            return f"取消失败: {str(e)}"
    
    # ==================== 音量控制功能 ====================
    
    def _init_audio_interface(self):
        """初始化Windows音频接口"""
        if self._platform != "windows":
            return False
        
        if hasattr(self, '_audio_volume') and self._audio_volume is not None:
            return True
        
        try:
            from pycaw.pycaw import AudioUtilities
            
            device = AudioUtilities.GetSpeakers()
            self._audio_volume = device.EndpointVolume
            log_info("SystemControlService", "Audio interface initialized successfully")
            return True
        except ImportError as e:
            log_error("SystemControlService", f"pycaw not installed: {e}")
            return False
        except Exception as e:
            log_error("SystemControlService", f"Failed to init audio interface: {e}")
            return False
    
    async def get_volume(self) -> VolumeInfo:
        """获取当前音量"""
        try:
            if self._platform == "windows":
                if self._init_audio_interface():
                    level = int(self._audio_volume.GetMasterVolumeLevelScalar() * 100)
                    is_muted = bool(self._audio_volume.GetMute())
                    return VolumeInfo(level=level, is_muted=is_muted)
                else:
                    return VolumeInfo(level=50, is_muted=False)
                
            elif self._platform == "darwin":
                result = subprocess.run(
                    ["osascript", "-e", "output volume of (get volume settings)"],
                    capture_output=True,
                    text=True
                )
                level = int(result.stdout.strip()) if result.stdout.strip().isdigit() else 50
                
                result = subprocess.run(
                    ["osascript", "-e", "output muted of (get volume settings)"],
                    capture_output=True,
                    text=True
                )
                is_muted = result.stdout.strip().lower() == "true"
                
                return VolumeInfo(level=level, is_muted=is_muted)
                
            elif self._platform == "linux":
                try:
                    result = subprocess.run(
                        ["amixer", "get", "Master"],
                        capture_output=True,
                        text=True
                    )
                    return VolumeInfo(level=50, is_muted=False)
                except:
                    return VolumeInfo(level=50, is_muted=False)
            else:
                return VolumeInfo(level=50, is_muted=False)
                
        except Exception as e:
            log_error("SystemControlService", f"Failed to get volume: {e}")
            return VolumeInfo(level=50, is_muted=False)
    
    async def set_volume(self, level: int) -> str:
        """
        设置音量
        
        Args:
            level: 音量级别 0-100
        """
        level = max(0, min(100, level))
        
        try:
            if self._platform == "windows":
                if self._init_audio_interface():
                    if self._audio_volume.GetMute():
                        self._audio_volume.SetMute(0, None)
                        log_info("SystemControlService", "Auto unmuted when setting volume")
                    self._audio_volume.SetMasterVolumeLevelScalar(level / 100.0, None)
                    log_info("SystemControlService", f"Volume set to {level}%")
                    return f"音量已设置为 {level}%"
                else:
                    return "无法初始化音频接口"
                
            elif self._platform == "darwin":
                subprocess.run(
                    ["osascript", "-e", f"set volume output volume {level}"],
                    check=True,
                    capture_output=True
                )
                log_info("SystemControlService", f"Volume set to {level}%")
                return f"音量已设置为 {level}%"
                
            elif self._platform == "linux":
                subprocess.run(
                    ["amixer", "set", "Master", f"{level}%"],
                    check=True,
                    capture_output=True
                )
                log_info("SystemControlService", f"Volume set to {level}%")
                return f"音量已设置为 {level}%"
            
            return f"不支持的平台: {self._platform}"
            
        except Exception as e:
            log_error("SystemControlService", f"Failed to set volume: {e}")
            return f"设置音量失败: {str(e)}"
    
    async def toggle_mute(self) -> str:
        """切换静音状态"""
        try:
            if self._platform == "windows":
                if self._init_audio_interface():
                    current_mute = self._audio_volume.GetMute()
                    new_mute = 0 if current_mute == 1 else 1
                    self._audio_volume.SetMute(new_mute, None)
                    status = "已静音" if new_mute == 1 else "已取消静音"
                    log_info("SystemControlService", f"Mute toggled: {status}")
                    return status
                else:
                    return "无法初始化音频接口"
                
            elif self._platform == "darwin":
                volume = await self.get_volume()
                new_mute = not volume.is_muted
                subprocess.run(
                    ["osascript", "-e", f"set volume output muted {str(new_mute).lower()}"],
                    check=True,
                    capture_output=True
                )
                return "已静音" if new_mute else "已取消静音"
                
            elif self._platform == "linux":
                subprocess.run(
                    ["amixer", "set", "Master", "toggle"],
                    check=True,
                    capture_output=True
                )
                return "静音状态已切换"
            else:
                return f"不支持的平台: {self._platform}"
                
        except Exception as e:
            log_error("SystemControlService", f"Failed to toggle mute: {e}")
            return f"切换静音失败: {str(e)}"
    
    # ==================== 系统信息功能 ====================
    
    async def get_system_info(self) -> SystemInfo:
        """获取系统信息"""
        return SystemInfo(
            platform=platform.system(),
            platform_version=platform.version(),
            processor=platform.processor(),
            hostname=platform.node(),
            username=os.getlogin() if hasattr(os, 'getlogin') else 'unknown'
        )
    
    def format_system_info(self, info: SystemInfo) -> str:
        """格式化系统信息"""
        lines = [
            "系统信息：",
            f"  操作系统: {info.platform} {info.platform_version}",
            f"  处理器: {info.processor}",
            f"  主机名: {info.hostname}",
            f"  用户名: {info.username}",
        ]
        return "\n".join(lines)
    
    # ==================== 截图功能 ====================
    
    async def take_screenshot(self) -> str:
        """
        截取屏幕
        
        Returns:
            截图文件路径
        """
        try:
            from PIL import ImageGrab
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{timestamp}.png"
            
            # 确定截图目录
            if self._screenshot_dir is None:
                try:
                    # 确保父目录存在
                    parent_dir = self._preferred_screenshot_dir.parent
                    if not parent_dir.exists():
                        parent_dir.mkdir(parents=True, exist_ok=True)
                        log_info("SystemControlService", f"Created parent dir: {parent_dir}")
                    
                    # 创建目标目录
                    self._preferred_screenshot_dir.mkdir(parents=True, exist_ok=True)
                    
                    # 测试写入权限
                    test_file = self._preferred_screenshot_dir / ".write_test"
                    test_file.touch()
                    test_file.unlink()
                    self._screenshot_dir = self._preferred_screenshot_dir
                    log_info("SystemControlService", f"Using screenshot dir: {self._screenshot_dir}")
                except Exception as e:
                    import tempfile
                    self._screenshot_dir = Path(tempfile.gettempdir()) / "ClawChat_screenshots"
                    self._screenshot_dir.mkdir(parents=True, exist_ok=True)
                    log_info("SystemControlService", f"Using fallback screenshot dir: {self._screenshot_dir} (preferred dir error: {e})")
            
            filepath = self._screenshot_dir / filename
            
            # 截图
            screenshot = ImageGrab.grab()
            screenshot.save(str(filepath))
            
            log_info("SystemControlService", f"Screenshot saved: {filepath}")
            return f"截图已保存到: {filepath}"
            
        except ImportError:
            log_error("SystemControlService", "PIL not installed")
            return "截图功能需要安装 Pillow: pip install Pillow"
        except PermissionError as e:
            log_error("SystemControlService", f"Permission denied for screenshot: {e}")
            return f"截图保存失败(权限不足): {str(e)}"
        except Exception as e:
            log_error("SystemControlService", f"Failed to take screenshot: {e}")
            return f"截图失败: {str(e)}"
    
    # ==================== 应用控制功能 ====================
    
    async def open_application(self, app_name: str) -> str:
        """
        打开应用程序
        
        Args:
            app_name: 应用名称或路径
        """
        try:
            if self._platform == "windows":
                # 使用 start 命令
                subprocess.Popen(
                    ["start", "", app_name],
                    shell=True
                )
            elif self._platform == "darwin":
                subprocess.Popen(
                    ["open", "-a", app_name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
            elif self._platform == "linux":
                subprocess.Popen(
                    [app_name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
            
            log_info("SystemControlService", f"Application opened: {app_name}")
            return f"已打开: {app_name}"
            
        except Exception as e:
            log_error("SystemControlService", f"Failed to open app: {e}")
            return f"打开应用失败: {str(e)}"
    
    async def close_application(self, app_name: str) -> str:
        """
        关闭应用程序
        
        Args:
            app_name: 应用名称
        """
        try:
            if self._platform == "windows":
                subprocess.run(
                    ["taskkill", "/IM", f"{app_name}.exe", "/F"],
                    check=True,
                    capture_output=True
                )
            elif self._platform == "darwin":
                subprocess.run(
                    ["pkill", "-x", app_name],
                    check=True,
                    capture_output=True
                )
            elif self._platform == "linux":
                subprocess.run(
                    ["pkill", "-x", app_name],
                    check=True,
                    capture_output=True
                )
            
            log_info("SystemControlService", f"Application closed: {app_name}")
            return f"已关闭: {app_name}"
            
        except subprocess.CalledProcessError:
            return f"未找到进程: {app_name}"
        except Exception as e:
            log_error("SystemControlService", f"Failed to close app: {e}")
            return f"关闭应用失败: {str(e)}"
