"""
信息查询服务 - 实现PC端系统信息查询功能
包括：系统状态、进程列表、网络状态、电池状态等
"""

import psutil
import platform
import socket
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

from .base import BaseService
from ..utils import log_info, log_error


@dataclass
class CPUInfo:
    """CPU信息"""
    usage_percent: float
    core_count: int
    thread_count: int
    frequency_mhz: float
    per_core_usage: List[float]


@dataclass
class MemoryInfo:
    """内存信息"""
    total_bytes: int
    available_bytes: int
    used_bytes: int
    usage_percent: float


@dataclass
class DiskInfo:
    """磁盘信息"""
    device: str
    mountpoint: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    usage_percent: float
    fstype: str


@dataclass
class NetworkInfo:
    """网络信息"""
    bytes_sent: int
    bytes_recv: int
    packets_sent: int
    packets_recv: int
    connections_count: int


@dataclass
class ProcessInfo:
    """进程信息"""
    pid: int
    name: str
    status: str
    cpu_percent: float
    memory_percent: float
    create_time: datetime
    username: str


@dataclass
class BatteryInfo:
    """电池信息"""
    percent: int
    is_charging: bool
    time_left: Optional[timedelta]


class InfoQueryService(BaseService):
    """
    信息查询服务
    
    功能：
    - 查询系统状态（CPU、内存、磁盘）
    - 查询进程列表
    - 查询网络状态
    - 查询电池状态（笔记本）
    """
    
    name = "info_query"
    version = "1.0.0"
    
    def __init__(self):
        super().__init__()
        self._last_network_io = None
        self._last_network_time = None
    
    async def initialize(self) -> None:
        """初始化服务"""
        log_info("InfoQueryService", "Service initialized")
    
    async def shutdown(self) -> None:
        """关闭服务"""
        log_info("InfoQueryService", "Service shutdown")
    
    # ==================== 系统状态查询 ====================
    
    async def get_system_status(self) -> str:
        """获取系统整体状态"""
        try:
            lines = ["系统状态概览", ""]
            
            # 系统信息
            lines.append(f"操作系统: {platform.system()} {platform.release()}")
            lines.append(f"主机名: {platform.node()}")
            lines.append(f"启动时间: {self._format_uptime(psutil.boot_time())}")
            lines.append("")
            
            # CPU
            cpu_info = self._get_cpu_info()
            lines.append(f"CPU: {cpu_info.usage_percent:.1f}%")
            lines.append(f"  核心数: {cpu_info.core_count} 核 {cpu_info.thread_count} 线程")
            lines.append(f"  频率: {cpu_info.frequency_mhz:.0f} MHz")
            lines.append("")
            
            # 内存
            mem_info = self._get_memory_info()
            lines.append(f"内存: {mem_info.usage_percent:.1f}%")
            lines.append(f"  总计: {self._format_bytes(mem_info.total_bytes)}")
            lines.append(f"  已用: {self._format_bytes(mem_info.used_bytes)}")
            lines.append(f"  可用: {self._format_bytes(mem_info.available_bytes)}")
            lines.append("")
            
            # 磁盘
            disk_infos = self._get_disk_info()
            lines.append("磁盘:")
            for disk in disk_infos[:3]:  # 最多显示3个磁盘
                lines.append(f"  {disk.mountpoint}: {disk.usage_percent:.1f}% "
                           f"({self._format_bytes(disk.used_bytes)}/{self._format_bytes(disk.total_bytes)})")
            
            return "\n".join(lines)
            
        except Exception as e:
            log_error("InfoQueryService", f"Get system status failed: {e}")
            return f"获取系统状态失败: {str(e)}"
    
    def _get_cpu_info(self) -> CPUInfo:
        """获取CPU信息"""
        return CPUInfo(
            usage_percent=psutil.cpu_percent(interval=0.5),
            core_count=psutil.cpu_count(logical=False),
            thread_count=psutil.cpu_count(logical=True),
            frequency_mhz=psutil.cpu_freq().current if psutil.cpu_freq() else 0,
            per_core_usage=psutil.cpu_percent(percpu=True, interval=0.1)
        )
    
    def _get_memory_info(self) -> MemoryInfo:
        """获取内存信息"""
        mem = psutil.virtual_memory()
        return MemoryInfo(
            total_bytes=mem.total,
            available_bytes=mem.available,
            used_bytes=mem.used,
            usage_percent=mem.percent
        )
    
    def _get_disk_info(self) -> List[DiskInfo]:
        """获取磁盘信息"""
        disks = []
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                disks.append(DiskInfo(
                    device=partition.device,
                    mountpoint=partition.mountpoint,
                    total_bytes=usage.total,
                    used_bytes=usage.used,
                    free_bytes=usage.free,
                    usage_percent=(usage.used / usage.total * 100),
                    fstype=partition.fstype
                ))
            except PermissionError:
                continue
        return disks
    
    def _format_bytes(self, bytes_val: int) -> str:
        """格式化字节数"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_val < 1024:
                return f"{bytes_val:.1f} {unit}"
            bytes_val /= 1024
        return f"{bytes_val:.1f} PB"
    
    def _format_uptime(self, boot_time: float) -> str:
        """格式化运行时间"""
        boot_datetime = datetime.fromtimestamp(boot_time)
        uptime = datetime.now() - boot_datetime
        
        days = uptime.days
        hours, remainder = divmod(uptime.seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        
        parts = []
        if days > 0:
            parts.append(f"{days}天")
        if hours > 0:
            parts.append(f"{hours}小时")
        if minutes > 0:
            parts.append(f"{minutes}分钟")
        
        return f"{boot_datetime.strftime('%Y-%m-%d %H:%M:%S')} (已运行 {' '.join(parts)})"
    
    # ==================== 进程列表查询 ====================
    
    async def get_process_list(self, limit: int = 15, sort_by: str = "memory") -> str:
        """
        获取进程列表
        
        Args:
            limit: 返回进程数量
            sort_by: 排序方式 (cpu/memory/name)
        """
        try:
            processes = []
            
            for proc in psutil.process_iter(['pid', 'name', 'status', 'cpu_percent', 
                                              'memory_percent', 'create_time', 'username']):
                try:
                    pinfo = proc.info
                    processes.append(ProcessInfo(
                        pid=pinfo['pid'],
                        name=pinfo['name'][:20],
                        status=pinfo['status'],
                        cpu_percent=pinfo['cpu_percent'] or 0,
                        memory_percent=pinfo['memory_percent'] or 0,
                        create_time=datetime.fromtimestamp(pinfo['create_time']),
                        username=pinfo['username'][:15] if pinfo['username'] else 'N/A'
                    ))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # 排序
            if sort_by == "cpu":
                processes.sort(key=lambda x: x.cpu_percent, reverse=True)
            elif sort_by == "memory":
                processes.sort(key=lambda x: x.memory_percent, reverse=True)
            else:
                processes.sort(key=lambda x: x.name.lower())
            
            # 格式化输出
            lines = [f"进程列表 (按{sort_by}排序，前{limit}个):", ""]
            lines.append(f"{'PID':<8} {'名称':<20} {'CPU%':<8} {'内存%':<8} {'状态':<10} {'用户':<15}")
            lines.append("-" * 75)
            
            for proc in processes[:limit]:
                lines.append(f"{proc.pid:<8} {proc.name:<20} {proc.cpu_percent:<8.1f} "
                           f"{proc.memory_percent:<8.1f} {proc.status:<10} {proc.username:<15}")
            
            return "\n".join(lines)
            
        except Exception as e:
            log_error("InfoQueryService", f"Get process list failed: {e}")
            return f"获取进程列表失败: {str(e)}"
    
    # ==================== 网络状态查询 ====================
    
    async def get_network_status(self) -> str:
        """获取网络状态"""
        try:
            lines = ["网络状态", ""]
            
            # 网络IO统计
            net_io = psutil.net_io_counters()
            lines.append("总流量统计:")
            lines.append(f"  发送: {self._format_bytes(net_io.bytes_sent)}")
            lines.append(f"  接收: {self._format_bytes(net_io.bytes_recv)}")
            lines.append(f"  发送包: {net_io.packets_sent:,}")
            lines.append(f"  接收包: {net_io.packets_recv:,}")
            lines.append("")
            
            # 网络接口
            lines.append("网络接口:")
            for iface, addrs in psutil.net_if_addrs().items():
                lines.append(f"  {iface}:")
                for addr in addrs:
                    if addr.family == socket.AF_INET:
                        lines.append(f"    IPv4: {addr.address}")
                    elif addr.family == socket.AF_INET6:
                        lines.append(f"    IPv6: {addr.address}")
                    elif addr.family == psutil.AF_LINK:
                        lines.append(f"    MAC: {addr.address}")
            
            lines.append("")
            
            # 网络连接
            connections = psutil.net_connections()
            established = sum(1 for c in connections if c.status == 'ESTABLISHED')
            listening = sum(1 for c in connections if c.status == 'LISTEN')
            
            lines.append(f"连接状态: {len(connections)} 个连接")
            lines.append(f"  ESTABLISHED: {established}")
            lines.append(f"  LISTENING: {listening}")
            
            return "\n".join(lines)
            
        except Exception as e:
            log_error("InfoQueryService", f"Get network status failed: {e}")
            return f"获取网络状态失败: {str(e)}"
    
    # ==================== 电池状态查询 ====================
    
    async def get_battery_status(self) -> str:
        """获取电池状态（笔记本）"""
        try:
            battery = psutil.sensors_battery()
            
            if not battery:
                return "此设备没有电池或无法获取电池信息"
            
            lines = ["电池状态", ""]
            lines.append(f"电量: {battery.percent}%")
            lines.append(f"电源状态: {'充电中' if battery.power_plugged else '使用电池'}")
            
            if not battery.power_plugged and battery.secsleft > 0:
                hours, remainder = divmod(battery.secsleft, 3600)
                minutes, _ = divmod(remainder, 60)
                lines.append(f"预计剩余时间: {hours}小时{minutes}分钟")
            
            # 电量图标
            percent = battery.percent
            if percent >= 80:
                icon = "🔋"
            elif percent >= 50:
                icon = "🔋"
            elif percent >= 20:
                icon = "🪫"
            else:
                icon = "🪫"
            
            if battery.power_plugged:
                icon = "🔌"
            
            lines.append(f"{icon} {'█' * (percent // 10)}{'░' * (10 - percent // 10)} {percent}%")
            
            return "\n".join(lines)
            
        except Exception as e:
            log_error("InfoQueryService", f"Get battery status failed: {e}")
            return f"获取电池状态失败: {str(e)}"
    
    # ==================== 获取特定进程信息 ====================
    
    async def get_process_info(self, pid: int) -> str:
        """
        获取特定进程详细信息
        
        Args:
            pid: 进程ID
        """
        try:
            proc = psutil.Process(pid)
            
            with proc.oneshot():
                lines = [
                    f"进程信息 (PID: {pid})",
                    "",
                    f"名称: {proc.name()}",
                    f"状态: {proc.status()}",
                    f"可执行文件: {proc.exe()}",
                    f"工作目录: {proc.cwd()}",
                    f"创建时间: {datetime.fromtimestamp(proc.create_time()).strftime('%Y-%m-%d %H:%M:%S')}",
                    "",
                    "资源使用:",
                    f"  CPU使用率: {proc.cpu_percent()}%",
                    f"  内存使用: {self._format_bytes(proc.memory_info().rss)}",
                    f"  内存使用率: {proc.memory_percent():.2f}%",
                    f"  线程数: {proc.num_threads()}",
                ]
                
                # 尝试获取网络连接
                try:
                    connections = proc.connections()
                    if connections:
                        lines.append("")
                        lines.append(f"网络连接: {len(connections)}个")
                        for conn in connections[:5]:
                            local = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "N/A"
                            remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "N/A"
                            lines.append(f"  {local} -> {remote} ({conn.status})")
                except psutil.AccessDenied:
                    pass
            
            return "\n".join(lines)
            
        except psutil.NoSuchProcess:
            return f"进程 {pid} 不存在"
        except Exception as e:
            log_error("InfoQueryService", f"Get process info failed: {e}")
            return f"获取进程信息失败: {str(e)}"
    
    # ==================== 杀死进程 ====================
    
    async def kill_process(self, pid: int, force: bool = False) -> str:
        """
        结束进程
        
        Args:
            pid: 进程ID
            force: 是否强制结束
        """
        try:
            proc = psutil.Process(pid)
            name = proc.name()
            
            if force:
                proc.kill()
            else:
                proc.terminate()
            
            log_info("InfoQueryService", f"Process killed: {name} (PID: {pid})")
            return f"已结束进程: {name} (PID: {pid})"
            
        except psutil.NoSuchProcess:
            return f"进程 {pid} 不存在"
        except psutil.AccessDenied:
            return f"无权结束进程 {pid}"
        except Exception as e:
            log_error("InfoQueryService", f"Kill process failed: {e}")
            return f"结束进程失败: {str(e)}"
