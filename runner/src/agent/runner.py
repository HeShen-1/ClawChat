import json
import re
from typing import Any, Dict, Optional, List
from ..llm import LLMClient
from ..tools import ToolRegistry
from .prompt import build_prompt, strip_markdown
from ..utils import log_info, log_error
from ..services.amap import AmapClient
from ..services.internet_cafe import InternetCafeService
from ..services.spa import SpaService
from ..services.system_control import SystemControlService
from ..services.file_manager import FileManagerService
from ..services.info_query import InfoQueryService
from ..core import (
    CommandEngine,
    CommandDefinition,
    CommandCategory,
    Parameter,
    ParameterType,
    ExecutionContext
)


class AgentRunner:
    def __init__(
        self,
        llm: LLMClient,
        tools: ToolRegistry,
        max_steps: int = 10
    ):
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps
        self.user_location: Optional[str] = None
        self.conversation_history: Dict[str, List[dict]] = {}
        self.amap_client: Optional[AmapClient] = None
        self.internet_cafe_service: Optional[InternetCafeService] = None
        self.spa_service: Optional[SpaService] = None
        
        # PC控制服务
        self.system_control: Optional[SystemControlService] = None
        self.file_manager: Optional[FileManagerService] = None
        self.info_query: Optional[InfoQueryService] = None
        
        # 指令引擎
        self.command_engine: Optional[CommandEngine] = None
        
        # 待确认的指令 {chat_id: (message, context)}
        self._pending_confirms: Dict[str, tuple] = {}
    
    def set_amap_client(self, amap_client: AmapClient):
        self.amap_client = amap_client
        self.internet_cafe_service = InternetCafeService(amap_client)
        self.spa_service = SpaService(amap_client)
    
    def init_pc_control_services(self):
        """初始化PC控制服务和指令引擎"""
        if self.command_engine is not None:
            return  # 已初始化
        
        log_info("Agent", "Initializing PC control services")
        
        # 初始化服务 - 允许访问所有用户目录
        self.system_control = SystemControlService()
        self.file_manager = FileManagerService(
            allowed_paths=[],  # 空列表表示允许所有路径（除了黑名单）
            download_dir="./downloads"
        )
        self.info_query = InfoQueryService()
        
        # 初始化指令引擎
        self.command_engine = CommandEngine()
        
        # 注册PC控制指令
        self._register_system_commands()
        self._register_file_commands()
        self._register_info_commands()
        
        log_info("Agent", "PC control services initialized")
    
    def _register_system_commands(self):
        """注册系统控制指令"""
        if not self.command_engine or not self.system_control:
            return
        
        # /锁屏
        self.command_engine.register_command(CommandDefinition(
            name="锁屏",
            aliases=["lock"],
            description="锁定电脑屏幕",
            category=CommandCategory.SYSTEM,
            handler=lambda **kwargs: self._handle_lock_screen()
        ))
        
        # /音量 - 支持位置参数
        self.command_engine.register_command(CommandDefinition(
            name="音量",
            aliases=["volume"],
            description="设置或查看音量 (例: /音量 50 或 /音量)",
            category=CommandCategory.SYSTEM,
            handler=lambda **kwargs: self._handle_volume(kwargs.get('args'))
        ))
        
        # /静音
        self.command_engine.register_command(CommandDefinition(
            name="静音",
            aliases=["mute"],
            description="静音/取消静音",
            category=CommandCategory.SYSTEM,
            handler=lambda **kwargs: self._handle_mute()
        ))
    
    def _register_file_commands(self):
        """注册文件管理指令"""
        if not self.command_engine or not self.file_manager:
            return
        
        # /文件列表 - 支持位置参数
        self.command_engine.register_command(CommandDefinition(
            name="文件列表",
            aliases=["ls", "dir", "list"],
            description="列出目录内容 (例: /文件列表 E:/Downloads)",
            category=CommandCategory.FILE,
            handler=lambda **kwargs: self._handle_list_files(kwargs.get('args', '.'))
        ))
        
        # /下载 - 支持位置参数
        self.command_engine.register_command(CommandDefinition(
            name="下载",
            aliases=["download", "dl"],
            description="从链接下载文件 (例: /下载 网盘链接)",
            category=CommandCategory.FILE,
            handler=lambda **kwargs: self._handle_download(kwargs.get('args', ''))
        ))
        
        # /创建文件夹
        self.command_engine.register_command(CommandDefinition(
            name="创建文件夹",
            aliases=["mkdir", "makedir"],
            description="创建文件夹 (例: /创建文件夹 E:/test)",
            category=CommandCategory.FILE,
            handler=lambda **kwargs: self._handle_create_directory(kwargs.get('args', ''))
        ))
    
    def _register_info_commands(self):
        """注册信息查询指令"""
        if not self.command_engine or not self.info_query:
            return
        
        # /系统状态
        self.command_engine.register_command(CommandDefinition(
            name="系统状态",
            aliases=["status", "sysinfo"],
            description="查看系统整体状态",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_system_status()
        ))
        
        # /电池状态
        self.command_engine.register_command(CommandDefinition(
            name="电池状态",
            aliases=["battery"],
            description="查看电池状态",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_battery_status()
        ))
        
        # /截图
        self.command_engine.register_command(CommandDefinition(
            name="截图",
            aliases=["screenshot", "screen", "ss"],
            description="截取屏幕",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_screenshot()
        ))
        
        # /进程列表
        self.command_engine.register_command(CommandDefinition(
            name="进程列表",
            aliases=["ps", "processes"],
            description="查看运行中的进程 (例: /进程列表 20)",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_process_list(kwargs.get('args'))
        ))
        
        # /网络状态
        self.command_engine.register_command(CommandDefinition(
            name="网络状态",
            aliases=["network", "net"],
            description="查看网络状态",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_network_status()
        ))
        
        # 注册生活服务指令
        self._register_life_service_commands()
    
    def _register_life_service_commands(self):
        """注册生活服务指令"""
        if not self.command_engine:
            return
        
        # /设置位置
        self.command_engine.register_command(CommandDefinition(
            name="设置位置",
            aliases=["setlocation", "location"],
            description="设置用户位置 (例: /设置位置 北京市海淀区中关村)",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_set_location_cmd(kwargs.get('args', ''), kwargs.get('chat_id', 'default'))
        ))
        
        # /上网
        self.command_engine.register_command(CommandDefinition(
            name="上网",
            aliases=["网吧", "internetcafe"],
            description="搜索附近网吧",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_internet_cafe_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        # /吃饭
        self.command_engine.register_command(CommandDefinition(
            name="吃饭",
            aliases=["美食", "餐厅", "restaurant"],
            description="搜索附近餐厅",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_restaurant_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        # /娱乐
        self.command_engine.register_command(CommandDefinition(
            name="娱乐",
            aliases=["entertainment"],
            description="查看娱乐场所选项",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_entertainment_cmd()
        ))
        
        # /选择娱乐
        self.command_engine.register_command(CommandDefinition(
            name="选择娱乐",
            aliases=["selectentertainment"],
            description="选择娱乐类型 (例: /选择娱乐 1)",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_entertainment_selection_cmd(kwargs.get('args', ''), kwargs.get('chat_id', 'default'))
        ))
        
        # /洗脚
        self.command_engine.register_command(CommandDefinition(
            name="洗脚",
            aliases=["足浴", "按摩", "spa"],
            description="搜索附近洗浴按摩场所",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_spa_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        # /帮助
        self.command_engine.register_command(CommandDefinition(
            name="帮助",
            aliases=["help", "?"],
            description="查看可用指令列表",
            category=CommandCategory.CUSTOM,
            handler=lambda **kwargs: self._handle_help_cmd()
        ))
    
    # ==================== 指令处理函数 ====================
    
    async def _handle_lock_screen(self) -> str:
        """处理锁屏指令"""
        if not self.system_control:
            return "系统控制服务未初始化"
        return await self.system_control.lock_screen()
    
    async def _handle_volume(self, args: Optional[str]) -> str:
        """处理音量指令"""
        if not self.system_control:
            return "系统控制服务未初始化"
        
        if args is None or args.strip() == '':
            # 获取当前音量
            info = await self.system_control.get_volume()
            return f"当前音量: {info.level}% {'(静音)' if info.is_muted else ''}"
        
        # 解析音量值
        try:
            level = int(args.strip().split()[0])
            level = max(0, min(100, level))
            return await self.system_control.set_volume(level)
        except ValueError:
            return "请输入有效的音量值 (0-100)"
    
    async def _handle_mute(self) -> str:
        """处理静音指令"""
        if not self.system_control:
            return "系统控制服务未初始化"
        return await self.system_control.toggle_mute()
    
    async def _handle_list_files(self, path: str) -> str:
        """处理文件列表指令"""
        if not self.file_manager:
            return "文件管理服务未初始化"
        path = path.strip() if path else '.'
        return await self.file_manager.list_directory(path)
    
    async def _handle_download(self, url: str) -> str:
        """处理下载指令"""
        if not self.file_manager:
            return "文件管理服务未初始化"
        
        url = url.strip()
        if not url:
            return "请提供下载链接 (例: /下载 https://example.com/file.zip)"
        
        # 检查URL格式
        if not url.startswith(('http://', 'https://')):
            return "请提供有效的URL (以 http:// 或 https:// 开头)"
        
        return await self.file_manager.download_file(url)
    
    async def _handle_create_directory(self, path: str) -> str:
        """处理创建文件夹指令"""
        if not self.file_manager:
            return "文件管理服务未初始化"
        
        path = path.strip()
        if not path:
            return "请提供文件夹路径 (例: /创建文件夹 E:/test)"
        
        return await self.file_manager.create_directory(path)
    
    async def _handle_system_status(self) -> str:
        """处理系统状态指令"""
        if not self.info_query:
            return "信息查询服务未初始化"
        return await self.info_query.get_system_status()
    
    async def _handle_battery_status(self) -> str:
        """处理电池状态指令"""
        if not self.info_query:
            return "信息查询服务未初始化"
        return await self.info_query.get_battery_status()
    
    async def _handle_screenshot(self) -> str:
        """处理截图指令"""
        if not self.system_control:
            return "系统控制服务未初始化"
        return await self.system_control.take_screenshot()
    
    async def _handle_process_list(self, args: Optional[str]) -> str:
        """处理进程列表指令"""
        if not self.info_query:
            return "信息查询服务未初始化"
        
        limit = 10
        if args:
            try:
                limit = int(args.strip().split()[0])
                limit = max(1, min(50, limit))
            except ValueError:
                pass
        
        return await self.info_query.get_process_list(limit)
    
    async def _handle_network_status(self) -> str:
        """处理网络状态指令"""
        if not self.info_query:
            return "信息查询服务未初始化"
        return await self.info_query.get_network_status()
    
    async def _handle_set_location_cmd(self, args: str, chat_id: str) -> str:
        """处理设置位置指令"""
        if not args or not args.strip():
            return "请提供位置信息 (例: /设置位置 北京市海淀区中关村)"
        
        address = args.strip()
        
        if not self.amap_client:
            return "地图服务未初始化，无法设置位置。"
        
        try:
            location = await self.amap_client.geocode(address)
            if not location:
                return f"无法解析地址: {address}，请尝试更详细的地址描述。"
            
            self.user_location = location
            log_info("Agent", "User location set", {"address": address, "location": location})
            return f"位置已设置为: {address}\n坐标: {location}"
        except Exception as e:
            log_error("Agent", "Failed to geocode address", {"address": address, "error": str(e)})
            return f"设置位置失败: {str(e)}"
    
    async def _handle_internet_cafe_cmd(self, chat_id: str) -> str:
        """处理网吧搜索指令"""
        return await self._handle_internet_cafe_command(f"/上网", chat_id)
    
    async def _handle_restaurant_cmd(self, chat_id: str) -> str:
        """处理餐厅搜索指令"""
        return await self._handle_restaurant_command("/吃饭", chat_id)
    
    async def _handle_entertainment_cmd(self) -> str:
        """处理娱乐场所指令"""
        return await self._handle_entertainment_command("/娱乐", "default")
    
    async def _handle_entertainment_selection_cmd(self, args: str, chat_id: str) -> str:
        """处理娱乐选择指令"""
        selection = args.strip() if args else ""
        return await self._handle_entertainment_selection(f"/选择娱乐 {selection}", chat_id)
    
    async def _handle_spa_cmd(self, chat_id: str) -> str:
        """处理洗浴按摩指令"""
        return await self._handle_spa_command("/洗脚", chat_id)
    
    async def _handle_help_cmd(self) -> str:
        """处理帮助指令"""
        return self.command_engine.get_help()
    
    def set_user_location(self, location: str):
        self.user_location = location
        log_info("Agent", "User location set", {"location": location})
    
    def _get_history(self, chat_id: str) -> List[dict]:
        return self.conversation_history.get(chat_id, [])
    
    def _add_to_history(self, chat_id: str, user_msg: str, assistant_msg: str):
        if chat_id not in self.conversation_history:
            self.conversation_history[chat_id] = []
        
        self.conversation_history[chat_id].append({
            "user": user_msg,
            "assistant": assistant_msg
        })
        
        if len(self.conversation_history[chat_id]) > 20:
            self.conversation_history[chat_id] = self.conversation_history[chat_id][-20:]
    
    async def run(self, message: str, context: list[str], chat_id: str = "default") -> str:
        log_info("Agent", "Processing message", {"message_length": len(message), "chat_id": chat_id})
        
        # 初始化PC控制服务（延迟初始化）
        self.init_pc_control_services()
        
        # 处理确认/取消指令
        if message.strip() in ["/确认", "/confirm", "确认"]:
            if chat_id in self._pending_confirms:
                pending_msg, pending_ctx = self._pending_confirms.pop(chat_id)
                # 强制执行危险指令
                result = await self._execute_command_force(pending_msg, pending_ctx, chat_id)
                return result
            else:
                return "没有待确认的操作"
        
        if message.strip() in ["/取消", "/cancel", "取消"]:
            if chat_id in self._pending_confirms:
                self._pending_confirms.pop(chat_id)
                return "已取消操作"
            else:
                return "没有待取消的操作"
        
        # 尝试使用指令引擎处理
        if self.command_engine and message.startswith("/"):
            try:
                ctx = ExecutionContext(
                    user_id=chat_id,
                    user_name="user",
                    platform="qq",
                    chat_id=chat_id,
                    chat_type="private",
                    timestamp=__import__('datetime').datetime.now(),
                    raw_message={"content": message},
                    session_id=chat_id
                )
                
                result = await self.command_engine.process(message, ctx)
                
                # 如果是指令且执行成功，返回结果
                if result.is_command:
                    if result.success:
                        log_info("Agent", "Command executed", {"message": result.message[:100]})
                        return result.message
                    elif result.need_confirm:
                        # 保存待确认的指令
                        self._pending_confirms[chat_id] = (message, context)
                        return result.confirm_prompt or "需要确认"
                    else:
                        return result.message or "执行失败"
                # 如果不是指令格式，继续交给LLM处理
            except Exception as e:
                log_error("Agent", "Command engine error", {"error": str(e)})
        
        enhanced_context = context.copy()
        if self.user_location:
            enhanced_context.append(f"用户当前位置坐标: {self.user_location}")
        
        history = self._get_history(chat_id)
        messages = build_prompt(message, enhanced_context, history)
        
        for step in range(self.max_steps):
            response = await self.llm.chat(messages)
            
            if response.get("tool_calls"):
                for tool_call in response["tool_calls"]:
                    result = await self._execute_tool(tool_call)
                    messages.append({
                        "role": "assistant",
                        "content": f"Tool result: {result}"
                    })
            else:
                content = response.get("content", "")
                content = strip_markdown(content)
                self._add_to_history(chat_id, message, content)
                log_info("Agent", "Response generated", {"response_length": len(content)})
                return content
        
        return "已达到最大调用次数"
    
    async def _handle_internet_cafe_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。\n例如：/设置位置 北京市海淀区中关村"
        
        log_info("Agent", "Handling internet cafe command", {"location": self.user_location})
        
        try:
            recommendations = await self.internet_cafe_service.recommend(
                self.user_location, 
                radius=5000, 
                limit=5
            )
            
            if not recommendations:
                return "附近5公里内没有找到网吧，请尝试扩大搜索范围或更换位置。"
            
            result_lines = ["附近网吧推荐："]
            result_lines.append("")
            
            for i, rec in enumerate(recommendations, 1):
                result_lines.append(f"{i}. {rec.poi.name}")
                result_lines.append(f"   地址: {rec.poi.address}")
                if rec.poi.distance:
                    result_lines.append(f"   距离: {rec.poi.distance:.0f}米")
                if rec.poi.rating:
                    result_lines.append(f"   评分: {rec.poi.rating:.1f}星")
                
                result_lines.append("   套餐:")
                for pkg in rec.packages[:3]:
                    result_lines.append(f"     - {pkg.name}: {pkg.price:.0f}元/{pkg.duration_hours:.0f}小时")
                
                if rec.route:
                    distance_km = rec.route.distance / 1000
                    duration_min = rec.route.duration / 60
                    result_lines.append(f"   步行: {distance_km:.1f}公里，约{duration_min:.0f}分钟")
                
                result_lines.append(f"   综合评分: {rec.score:.1f}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Internet cafe search failed", {"error": str(e)})
            return f"搜索网吧时出错: {str(e)}"
    
    async def _handle_restaurant_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        log_info("Agent", "Handling restaurant command", {"location": self.user_location})
        
        try:
            pois = await self.amap_client.search_restaurants(self.user_location, radius=3000, limit=10)
            
            if not pois:
                return "附近3公里内没有找到餐厅。"
            
            sorted_pois = sorted(
                [p for p in pois if p.rating],
                key=lambda x: x.rating or 0,
                reverse=True
            )[:8]
            
            if not sorted_pois:
                sorted_pois = pois[:8]
            
            result_lines = ["附近餐厅推荐："]
            result_lines.append("")
            
            for i, poi in enumerate(sorted_pois, 1):
                result_lines.append(f"{i}. {poi.name}")
                result_lines.append(f"   地址: {poi.address}")
                if poi.distance:
                    result_lines.append(f"   距离: {poi.distance:.0f}米")
                if poi.rating:
                    result_lines.append(f"   评分: {poi.rating:.1f}星")
                if poi.cost:
                    result_lines.append(f"   人均: {poi.cost:.0f}元")
                if poi.tel:
                    result_lines.append(f"   电话: {poi.tel}")
                
                reasons = []
                if poi.rating and poi.rating >= 4.5:
                    reasons.append("口碑极佳")
                elif poi.rating and poi.rating >= 4.0:
                    reasons.append("评价不错")
                if poi.cost:
                    if poi.cost <= 30:
                        reasons.append("经济实惠")
                    elif poi.cost <= 60:
                        reasons.append("性价比适中")
                    else:
                        reasons.append("中高档消费")
                
                if reasons:
                    result_lines.append(f"   推荐理由: {'，'.join(reasons)}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Restaurant search failed", {"error": str(e)})
            return f"搜索餐厅时出错: {str(e)}"
    
    async def _handle_entertainment_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        return """请选择娱乐类型：
1. KTV
2. 棋牌室
3. 电影院
4. 健身房
5. 桌游吧

发送 /选择娱乐 数字 来选择，例如：/选择娱乐 1"""
    
    async def _handle_entertainment_selection(self, message: str, chat_id: str) -> str:
        if not self.amap_client or not self.user_location:
            return "服务未就绪，请确保已设置位置。"
        
        try:
            parts = message.split()
            if len(parts) < 2:
                return "请指定娱乐类型编号，例如：/选择娱乐 1"
            
            selection = parts[1]
            type_map = {
                "1": "KTV",
                "2": "棋牌室",
                "3": "电影院",
                "4": "健身房",
                "5": "桌游吧"
            }
            
            entertainment_type = type_map.get(selection)
            if not entertainment_type:
                return "无效的选择，请发送 /娱乐 查看选项。"
            
            pois = await self.amap_client.search_around(
                self.user_location,
                keywords=entertainment_type,
                radius=5000,
                limit=5
            )
            
            if not pois:
                return f"附近5公里内没有找到{entertainment_type}。"
            
            result_lines = [f"附近{entertainment_type}推荐："]
            result_lines.append("")
            
            for i, poi in enumerate(pois, 1):
                result_lines.append(f"{i}. {poi.name}")
                result_lines.append(f"   地址: {poi.address}")
                if poi.distance:
                    result_lines.append(f"   距离: {poi.distance:.0f}米")
                if poi.rating:
                    result_lines.append(f"   评分: {poi.rating:.1f}星")
                if poi.tel:
                    result_lines.append(f"   电话: {poi.tel}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Entertainment search failed", {"error": str(e)})
            return f"搜索娱乐场所时出错: {str(e)}"
    
    async def _handle_spa_command(self, message: str, chat_id: str) -> str:
        if not self.spa_service:
            return "洗浴按摩服务未初始化。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        log_info("Agent", "Handling spa command", {"location": self.user_location})
        
        try:
            recommendations = await self.spa_service.recommend(
                self.user_location,
                radius=5000,
                limit=5
            )
            
            if not recommendations:
                return "附近5公里内没有找到洗浴按摩场所。"
            
            result_lines = ["附近洗浴按摩推荐："]
            result_lines.append("")
            
            for i, rec in enumerate(recommendations, 1):
                result_lines.append(f"{i}. {rec.name}")
                result_lines.append(f"   地址: {rec.address}")
                if rec.distance:
                    result_lines.append(f"   距离: {rec.distance:.0f}米")
                if rec.rating:
                    result_lines.append(f"   评分: {rec.rating:.1f}星")
                if rec.price:
                    result_lines.append(f"   人均: {rec.price:.0f}元")
                if rec.phone:
                    result_lines.append(f"   电话: {rec.phone}")
                
                if rec.technicians:
                    result_lines.append("   推荐技师:")
                    for tech in rec.technicians[:3]:
                        result_lines.append(f"     - {tech['id']}号: {tech['specialty']}")
                
                if rec.highlights:
                    result_lines.append(f"   特色: {', '.join(rec.highlights)}")
                
                result_lines.append(f"   综合评分: {rec.score:.1f}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Spa search failed", {"error": str(e)})
            return f"搜索洗浴按摩场所时出错: {str(e)}"
    
    async def _execute_tool(self, tool_call: dict) -> str:
        tool_name = tool_call.get("name", "")
        parameters = tool_call.get("parameters", {})
        
        log_info("Agent", "Executing tool", {"tool": tool_name, "params": parameters})
        
        try:
            result = await self.tools.execute(tool_name, parameters)
            return str(result)
        except Exception as e:
            log_error("Agent", "Tool execution failed", {"tool": tool_name, "error": str(e)})
            return f"工具执行失败: {str(e)}"
    
    async def _execute_command_force(self, message: str, context: list[str], chat_id: str) -> str:
        """强制执行危险指令（已确认）"""
        if not self.command_engine:
            return "指令引擎未初始化"
        
        # 解析指令名和参数
        parts = message.split(maxsplit=1)
        cmd_name = parts[0][1:].lower()  # 移除/前缀
        args = parts[1] if len(parts) > 1 else ""
        
        # 根据指令名执行对应的处理函数
        try:
            # 删除文件
            if cmd_name in ["删除文件", "rm", "delete", "del"]:
                return await self._handle_delete_file(args)
            
            # 关机
            if cmd_name in ["关机", "shutdown"]:
                if self.system_control:
                    return await self.system_control.shutdown()
                return "系统控制服务未初始化"
            
            # 重启
            if cmd_name in ["重启", "restart"]:
                if self.system_control:
                    return await self.system_control.restart()
                return "系统控制服务未初始化"
            
            return f"未知指令: {cmd_name}"
            
        except Exception as e:
            log_error("Agent", f"Failed to execute command: {e}")
            return f"执行失败: {str(e)}"
