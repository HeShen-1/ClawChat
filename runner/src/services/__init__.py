from .amap import AmapClient, POI, Route, RouteStep
from .internet_cafe import InternetCafeService, InternetCafeRecommendation, InternetCafePackage
from .spa import SpaService, SpaRecommendation
from .system_control import SystemControlService, SystemInfo, VolumeInfo
from .file_manager import FileManagerService, FileInfo, DirectoryInfo
from .info_query import InfoQueryService, CPUInfo, MemoryInfo, DiskInfo, NetworkInfo, ProcessInfo, BatteryInfo
from .feishu_drive import FeishuDriveService, FeishuDriveConfig
from .dingtalk_drive import DingtalkDriveService, DingtalkDriveConfig
from .base import BaseService

__all__ = [
    # 高德地图服务
    'AmapClient', 'POI', 'Route', 'RouteStep',
    # 生活服务
    'InternetCafeService', 'InternetCafeRecommendation', 'InternetCafePackage',
    'SpaService', 'SpaRecommendation',
    # PC端控制服务
    'SystemControlService', 'SystemInfo', 'VolumeInfo',
    'FileManagerService', 'FileInfo', 'DirectoryInfo',
    'InfoQueryService', 'CPUInfo', 'MemoryInfo', 'DiskInfo', 'NetworkInfo', 'ProcessInfo', 'BatteryInfo',
    # 云盘服务
    'FeishuDriveService', 'FeishuDriveConfig',
    'DingtalkDriveService', 'DingtalkDriveConfig',
    # 基础类
    'BaseService'
]
