import json
import re
from typing import Any, Dict, Optional, List
from ..llm import LLMGateway, create_gateway, Message, ToolDefinition
from ..tools import ToolRegistry, ToolExecutor
from ..memory import MemoryManager, create_memory_manager
from ..skills import SkillManager, create_skill_manager
from .prompts import build_prompt, strip_markdown, SYSTEM_PROMPT, get_prompt_manager
from ..utils import log_info, log_error, log_warn
from ..services.amap import AmapClient
from ..services.internet_cafe import InternetCafeService
from ..services.spa import SpaService
from ..services.system_control import SystemControlService
from ..services.file_manager import FileManagerService
from ..services.info_query import InfoQueryService
from ..services.daily_report import DailyReportService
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
        llm: Optional[LLMGateway] = None,
        tools: Optional[ToolRegistry] = None,
        max_steps: int = 10,
        config: Optional[Dict[str, Any]] = None
    ):
        self.config = config or {}
        
        if llm:
            self.llm = llm
        else:
            self.llm = create_gateway(self.config.get("llm", {}))
        
        self.tools = tools or ToolRegistry()
        self.tool_executor = ToolExecutor(self.tools)
        self.max_steps = max_steps
        self._tool_definitions_cache: Optional[List[ToolDefinition]] = None
        
        self.user_location: Optional[str] = None
        self.amap_client: Optional[AmapClient] = None
        self.internet_cafe_service: Optional[InternetCafeService] = None
        self.spa_service: Optional[SpaService] = None
        self.daily_report_service: Optional[DailyReportService] = None
        
        self.system_control: Optional[SystemControlService] = None
        self.file_manager: Optional[FileManagerService] = None
        self.info_query: Optional[InfoQueryService] = None
        
        self.command_engine: Optional[CommandEngine] = None
        
        self._pending_confirms: Dict[str, tuple] = {}
        
        memory_config = self.config.get("memory", {})
        self.memory_manager = create_memory_manager(memory_config)
        
        skills_config = self.config.get("skills", {})
        skills_config["llm_gateway"] = self.llm
        skills_config["tool_executor"] = self.tool_executor
        self.skill_manager = create_skill_manager(skills_config)
    
    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> "AgentRunner":
        return cls(config=config)
    
    def set_amap_client(self, amap_client: AmapClient):
        self.amap_client = amap_client
        self.internet_cafe_service = InternetCafeService(amap_client)
        self.spa_service = SpaService(amap_client)
    
    def set_daily_report_service(self, daily_report_service: DailyReportService):
        self.daily_report_service = daily_report_service
        log_info("Agent", "Daily report service set")
    
    def init_pc_control_services(self):
        if self.command_engine is not None:
            return
        
        log_info("Agent", "Initializing PC control services")
        
        self.system_control = SystemControlService()
        self.file_manager = FileManagerService(
            allowed_paths=[],
            download_dir="./downloads"
        )
        self.info_query = InfoQueryService()
        
        self.command_engine = CommandEngine()
        
        self._register_system_commands()
        self._register_file_commands()
        self._register_info_commands()
        
        log_info("Agent", "PC control services initialized")
    
    def _register_system_commands(self):
        if not self.command_engine or not self.system_control:
            return
        
        self.command_engine.register_command(CommandDefinition(
            name="锁屏",
            aliases=["lock"],
            description="锁定电脑屏幕",
            category=CommandCategory.SYSTEM,
            handler=lambda **kwargs: self._handle_lock_screen()
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="音量",
            aliases=["volume"],
            description="设置或查看音量 (例: /音量 50 或 /音量)",
            category=CommandCategory.SYSTEM,
            handler=lambda **kwargs: self._handle_volume(kwargs.get('args'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="静音",
            aliases=["mute"],
            description="静音/取消静音",
            category=CommandCategory.SYSTEM,
            handler=lambda **kwargs: self._handle_mute()
        ))
    
    def _register_file_commands(self):
        if not self.command_engine or not self.file_manager:
            return
        
        self.command_engine.register_command(CommandDefinition(
            name="文件列表",
            aliases=["ls", "dir", "list"],
            description="列出目录内容 (例: /文件列表 E:/Downloads)",
            category=CommandCategory.FILE,
            handler=lambda **kwargs: self._handle_list_files(kwargs.get('args', '.'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="下载",
            aliases=["download", "dl"],
            description="从链接下载文件 (例: /下载 网盘链接)",
            category=CommandCategory.FILE,
            handler=lambda **kwargs: self._handle_download(kwargs.get('args', ''))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="创建文件夹",
            aliases=["mkdir", "makedir"],
            description="创建文件夹 (例: /创建文件夹 E:/test)",
            category=CommandCategory.FILE,
            handler=lambda **kwargs: self._handle_create_directory(kwargs.get('args', ''))
        ))
    
    def _register_info_commands(self):
        if not self.command_engine or not self.info_query:
            return
        
        self.command_engine.register_command(CommandDefinition(
            name="系统状态",
            aliases=["status", "sysinfo"],
            description="查看系统整体状态",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_system_status()
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="电池状态",
            aliases=["battery", "电量"],
            description="查看电池状态",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_battery_status()
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="截图",
            aliases=["screenshot", "screen", "ss"],
            description="截取屏幕",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_screenshot()
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="进程列表",
            aliases=["ps", "processes"],
            description="查看运行中的进程 (例: /进程列表 20)",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_process_list(kwargs.get('args'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="网络状态",
            aliases=["network", "net"],
            description="查看网络状态",
            category=CommandCategory.INFO,
            handler=lambda **kwargs: self._handle_network_status()
        ))
        
        self._register_life_service_commands()
    
    def _register_life_service_commands(self):
        if not self.command_engine:
            return
        
        self.command_engine.register_command(CommandDefinition(
            name="设置位置",
            aliases=["setlocation", "location"],
            description="设置用户位置 (例: /设置位置 北京市海淀区中关村)",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_set_location_cmd(kwargs.get('args', ''), kwargs.get('chat_id', 'default'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="上网",
            aliases=["网吧", "internetcafe"],
            description="搜索附近网吧",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_internet_cafe_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="吃饭",
            aliases=["美食", "餐厅", "restaurant"],
            description="搜索附近餐厅",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_restaurant_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="娱乐",
            aliases=["entertainment"],
            description="查看娱乐场所选项",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_entertainment_cmd()
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="选择娱乐",
            aliases=["selectentertainment"],
            description="选择娱乐类型 (例: /选择娱乐 1)",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_entertainment_selection_cmd(kwargs.get('args', ''), kwargs.get('chat_id', 'default'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="洗脚",
            aliases=["足浴", "按摩", "spa"],
            description="搜索附近洗浴按摩场所",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_spa_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="喝咖啡",
            aliases=["咖啡", "coffee", "cafe"],
            description="搜索附近咖啡馆",
            category=CommandCategory.LIFE_SERVICE,
            handler=lambda **kwargs: self._handle_cafe_cmd(kwargs.get('chat_id', 'default'))
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="帮助",
            aliases=["help", "?"],
            description="查看可用指令列表",
            category=CommandCategory.CUSTOM,
            handler=lambda **kwargs: self._handle_help_cmd()
        ))
        
        self.command_engine.register_command(CommandDefinition(
            name="日报",
            aliases=["daily", "ai日报", "今日AI"],
            description="获取今日AI日报（AI增强版，约30-60秒，使用LLM深度分析）",
            category=CommandCategory.CUSTOM,
            handler=lambda context, **kwargs: self._handle_daily_report_cmd(context),
            timeout=120
        ))
    
    async def _handle_lock_screen(self) -> str:
        if not self.system_control:
            return "系统控制服务未初始化"
        return await self.system_control.lock_screen()
    
    async def _handle_volume(self, args: Optional[str]) -> str:
        if not self.system_control:
            return "系统控制服务未初始化"
        
        if args is None or args.strip() == '':
            info = await self.system_control.get_volume()
            return f"当前音量: {info.level}% {'(静音)' if info.is_muted else ''}"
        
        try:
            level = int(args.strip().split()[0])
            level = max(0, min(100, level))
            return await self.system_control.set_volume(level)
        except ValueError:
            return "请输入有效的音量值 (0-100)"
    
    async def _handle_mute(self) -> str:
        if not self.system_control:
            return "系统控制服务未初始化"
        return await self.system_control.toggle_mute()
    
    async def _handle_list_files(self, path: str) -> str:
        if not self.file_manager:
            return "文件管理服务未初始化"
        path = path.strip() if path else '.'
        return await self.file_manager.list_directory(path)
    
    async def _handle_download(self, url: str) -> str:
        if not self.file_manager:
            return "文件管理服务未初始化"
        
        url = url.strip()
        if not url:
            return "请提供下载链接 (例: /下载 https://example.com/file.zip)"
        
        if not url.startswith(('http://', 'https://')):
            return "请提供有效的URL (以 http:// 或 https:// 开头)"
        
        return await self.file_manager.download_file(url)
    
    async def _handle_create_directory(self, path: str) -> str:
        if not self.file_manager:
            return "文件管理服务未初始化"
        
        path = path.strip()
        if not path:
            return "请提供文件夹路径 (例: /创建文件夹 E:/test)"
        
        return await self.file_manager.create_directory(path)
    
    async def _handle_system_status(self) -> str:
        if not self.info_query:
            return "信息查询服务未初始化"
        return await self.info_query.get_system_status()
    
    async def _handle_battery_status(self) -> str:
        if not self.info_query:
            return "信息查询服务未初始化"
        return await self.info_query.get_battery_status()
    
    async def _handle_screenshot(self) -> str:
        if not self.system_control:
            return "系统控制服务未初始化"
        return await self.system_control.take_screenshot()
    
    async def _handle_process_list(self, args: Optional[str]) -> str:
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
        if not self.info_query:
            return "信息查询服务未初始化"
        return await self.info_query.get_network_status()
    
    async def _handle_set_location_cmd(self, args: str, chat_id: str) -> str:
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
        return await self._handle_internet_cafe_command(f"/上网", chat_id)
    
    async def _handle_restaurant_cmd(self, chat_id: str) -> str:
        return await self._handle_restaurant_command("/吃饭", chat_id)
    
    async def _handle_entertainment_cmd(self) -> str:
        return await self._handle_entertainment_command("/娱乐", "default")
    
    async def _handle_entertainment_selection_cmd(self, args: str, chat_id: str) -> str:
        selection = args.strip() if args else ""
        return await self._handle_entertainment_selection(f"/选择娱乐 {selection}", chat_id)
    
    async def _handle_spa_cmd(self, chat_id: str) -> str:
        return await self._handle_spa_command("/洗脚", chat_id)
    
    async def _handle_cafe_cmd(self, chat_id: str) -> str:
        return await self._handle_cafe_command("/喝咖啡", chat_id)
    
    async def _handle_help_cmd(self) -> str:
        return self.command_engine.get_help()
    
    async def _handle_daily_report_cmd(self, context, use_llm: bool = True, force_regenerate: bool = False) -> str:
        if not self.daily_report_service:
            return "日报服务未启用，请联系管理员配置Tavily API密钥。"
        
        chat_id = context.chat_id
        platform = context.platform
        
        log_info("Agent", "Handling daily report command", {"chat_id": chat_id, "platform": platform, "use_llm": use_llm, "force_regenerate": force_regenerate})
        
        try:
            from pathlib import Path
            template_path = Path(__file__).parent.parent.parent.parent / "AI日报.md"
            output_dir = Path(__file__).parent.parent.parent.parent / "data" / "daily_reports"
            
            upload_to_feishu = platform == 'feishu'
            upload_to_dingtalk = platform == 'dingtalk'
            
            report, local_path, feishu_token = await self.daily_report_service.generate_and_upload_report(
                use_llm=use_llm,
                output_dir=str(output_dir),
                template_path=str(template_path),
                upload_to_feishu=upload_to_feishu,
                permission_user_id=chat_id,
                force_regenerate=force_regenerate
            )
            
            dingtalk_result = None
            if upload_to_dingtalk:
                user_id = None
                if hasattr(self, '_current_sender') and self._current_sender:
                    user_id = self._current_sender.get('staffId') or self._current_sender.get('unionId')
                    log_info("Agent", "Got user ID from sender", {"staffId": self._current_sender.get('staffId'), "unionId": self._current_sender.get('unionId'), "using": user_id})
                
                if not user_id:
                    log_warn("Agent", "No staffId/unionId found in sender, falling back to chat_id", {"chat_id": chat_id})
                    user_id = chat_id
                
                dingtalk_result = await self.daily_report_service.upload_report_to_dingtalk(
                    report,
                    union_id=user_id,
                    template_path=str(template_path),
                    folder_name="AI日报"
                )
                
                log_info("Agent", "Dingtalk upload result", {"result": dingtalk_result})
            
            await self._save_conversation(chat_id, "/日报", f"日报已生成: {report.date}")
            
            log_info("Agent", "Daily report generated", {
                "date": report.date, 
                "local_path": local_path,
                "feishu_token": feishu_token,
                "dingtalk_result": dingtalk_result,
                "enhanced": use_llm,
                "platform": platform
            })
            
            if platform == 'dingtalk':
                if dingtalk_result and dingtalk_result.get("success"):
                    return "📰 今日AI日报已生成，可以在 钉盘 -> 我的文件\\AI日报 中查看"
                elif dingtalk_result:
                    return f"📰 今日AI日报已生成本地文件，但上传钉盘失败: {dingtalk_result.get('error', '未知错误')}"
                else:
                    return "📰 今日AI日报已生成本地文件"
            elif platform == 'feishu':
                return "📰 今日AI日报已生成，可以在云文档 -> 云盘 -> 我的文件夹\\AI日报 中查看"
            else:
                return f"📰 今日AI日报已生成 ({report.date})"
            
        except Exception as e:
            log_error("Agent", "Daily report generation failed", {"error": str(e)})
            return f"生成日报时出错: {str(e)}"
    
    def set_user_location(self, location: str):
        self.user_location = location
        log_info("Agent", "User location set", {"location": location})
    
    async def run(
        self,
        message: str,
        context: list[str],
        chat_id: str = "default",
        chat_type: str = "private",
        platform: str = "qq",
        sender: dict = None
    ) -> str:
        log_info("Agent", "Processing message", {
            "message_length": len(message),
            "chat_id": chat_id,
            "chat_type": chat_type,
            "platform": platform,
            "has_sender": sender is not None
        })
        
        # 保存 sender 信息供后续使用
        self._current_sender = sender
        
        self.init_pc_control_services()
        
        if message.strip() in ["/确认", "/confirm", "确认"]:
            if chat_id in self._pending_confirms:
                pending_msg, pending_ctx = self._pending_confirms.pop(chat_id)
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
        
        if self.command_engine and message.startswith("/"):
            try:
                ctx = ExecutionContext(
                    user_id=chat_id,
                    user_name="user",
                    platform=platform,
                    chat_id=chat_id,
                    chat_type=chat_type,
                    timestamp=__import__('datetime').datetime.now(),
                    raw_message={"content": message},
                    session_id=chat_id
                )
                
                result = await self.command_engine.process(message, ctx)
                
                if result.is_command:
                    if result.success:
                        log_info("Agent", "Command executed", {"message": result.message[:100]})
                        return result.message
                    elif result.need_confirm:
                        self._pending_confirms[chat_id] = (message, context)
                        return result.confirm_prompt or "需要确认"
                    else:
                        return result.message or "执行失败"
            except Exception as e:
                log_error("Agent", "Command engine error", {"error": str(e)})
        
        matched_skill = self.skill_manager.match_skill(message)
        if matched_skill:
            log_info("Agent", "Skill matched", {"skill": matched_skill.metadata.name})
            return await self._execute_skill(matched_skill, message, chat_id)
        
        return await self._run_llm_conversation(message, context, chat_id, chat_type)
    
    async def run_stream(
        self,
        message: str,
        context: list[str],
        chat_id: str = "default",
        chat_type: str = "private",
        platform: str = "qq",
        sender: dict = None
    ):
        from typing import AsyncIterator

        log_info("Agent", "Processing message (stream)", {
            "message_length": len(message),
            "chat_id": chat_id,
            "chat_type": chat_type,
            "platform": platform,
            "has_sender": sender is not None
        })

        # 保存 sender 信息供后续使用
        self._current_sender = sender
        
        self.init_pc_control_services()
        
        if message.strip() in ["/确认", "/confirm", "确认"]:
            if chat_id in self._pending_confirms:
                pending_msg, pending_ctx = self._pending_confirms.pop(chat_id)
                result = await self._execute_command_force(pending_msg, pending_ctx, chat_id)
                yield result
                return
            else:
                yield "没有待确认的操作"
                return
        
        if message.strip() in ["/取消", "/cancel", "取消"]:
            if chat_id in self._pending_confirms:
                self._pending_confirms.pop(chat_id)
                yield "已取消操作"
                return
            else:
                yield "没有待取消的操作"
                return
        
        if self.command_engine and message.startswith("/"):
            try:
                ctx = ExecutionContext(
                    user_id=chat_id,
                    user_name="user",
                    platform=platform,
                    chat_id=chat_id,
                    chat_type=chat_type,
                    timestamp=__import__('datetime').datetime.now(),
                    raw_message={"content": message},
                    session_id=chat_id
                )
                
                result = await self.command_engine.process(message, ctx)
                
                if result.is_command:
                    if result.success:
                        log_info("Agent", "Command executed (stream)", {"message": result.message[:100]})
                        yield result.message
                        return
                    elif result.need_confirm:
                        self._pending_confirms[chat_id] = (message, context)
                        yield result.confirm_prompt or "需要确认"
                        return
                    else:
                        yield result.message or "执行失败"
                        return
            except Exception as e:
                log_error("Agent", "Command engine error", {"error": str(e)})
                yield f"命令执行出错: {str(e)}"
                return
        
        matched_skill = self.skill_manager.match_skill(message)
        if matched_skill:
            log_info("Agent", "Skill matched (stream)", {"skill": matched_skill.metadata.name})
            result = await self._execute_skill(matched_skill, message, chat_id)
            yield result
            return
        
        async for chunk in self._run_llm_conversation_stream(message, context, chat_id, chat_type):
            yield chunk
    
    async def _run_llm_conversation_stream(self, message: str, context: list[str], chat_id: str, chat_type: str = "private"):
        enhanced_context = context.copy()
        if self.user_location:
            enhanced_context.append(f"用户当前位置坐标: {self.user_location}")
        
        memory_context = await self.memory_manager.get_context(
            chat_id, 
            message, 
            chat_type=chat_type
        )
        messages = self._build_messages_from_memory(memory_context, message, enhanced_context)
        tool_definitions = self._get_tool_definitions()
        
        full_content = ""
        
        try:
            async for chunk in self.llm.chat_stream_with_tool_execution(
                messages=messages,
                tools=tool_definitions,
                max_iterations=self.max_steps,
                tool_executor=self._execute_llm_tool
            ):
                if chunk.content:
                    full_content += chunk.content
                    yield chunk.content
            
            if not full_content or full_content.strip() == "":
                full_content = "我已完成您的请求,请您进行检查."
                yield full_content
            
            log_info("Agent", "Stream response completed", {"response_length": len(full_content)})
            
        except Exception as e:
            log_error("Agent", "LLM stream conversation failed", {"error": str(e)})
            yield f"对话处理出错: {str(e)}"
    
    async def _execute_skill(self, skill, message: str, chat_id: str) -> str:
        try:
            log_info("Agent", "Executing skill", {"skill": skill.metadata.name, "message": message[:50]})
            
            memory_context = await self.memory_manager.get_context(chat_id)
            
            result = await self.skill_manager.execute_skill(
                skill_id=skill.metadata.id,
                message=message,
                context={
                    "chat_id": chat_id,
                    "user_location": self.user_location,
                    "memory_context": memory_context
                }
            )
            
            if result.success:
                log_info("Agent", "Skill execution completed", {"skill": skill.metadata.name, "response_length": len(result.response)})
                return result.response
            else:
                log_error("Agent", "Skill execution failed", {"skill": skill.metadata.name, "error": result.error})
                return f"技能执行失败: {result.error}"
        except Exception as e:
            log_error("Agent", "Skill execution failed", {"skill": skill.metadata.name, "error": str(e)})
            return f"技能执行出错: {str(e)}"
    
    async def _run_llm_conversation(self, message: str, context: list[str], chat_id: str, chat_type: str = "private") -> str:
        enhanced_context = context.copy()
        if self.user_location:
            enhanced_context.append(f"用户当前位置坐标: {self.user_location}")
        
        memory_context = await self.memory_manager.get_context(
            chat_id, 
            message, 
            chat_type=chat_type
        )
        
        messages = self._build_messages_from_memory(memory_context, message, enhanced_context)
        
        tool_definitions = self._get_tool_definitions()
        
        try:
            response = await self.llm.chat_with_tool_execution(
                messages=messages,
                tools=tool_definitions,
                max_iterations=self.max_steps,
                tool_executor=self._execute_llm_tool
            )
            
            content = response.content or ""
            
            if not content or content.strip() == "":
                content = "我已完成您的请求,请您进行检查."
                log_error("Agent", "Empty response detected, using fallback", {"original_content": response.content})
            
            log_info("Agent", "Response generated", {"response_length": len(content)})
            return content
            
        except Exception as e:
            log_error("Agent", "LLM conversation failed", {"error": str(e)})
            return f"对话处理出错: {str(e)}"
    
    def _build_messages_from_memory(self, memory_context, message: str, context: list[str]) -> List[Message]:
        messages = []
        
        messages.append(Message(
            role="system",
            content=SYSTEM_PROMPT
        ))
        
        if context:
            for ctx in context:
                messages.append(Message(
                    role="system",
                    content=f"上下文信息: {ctx}"
                ))
        
        if memory_context.long_term_memories:
            long_term_content = "## 长期记忆\n" + "\n".join(
                f"- {mem}" for mem in memory_context.long_term_memories[:10]
            )
            messages.append(Message(
                role="system",
                content=long_term_content
            ))
        
        if memory_context.daily_memories:
            daily_content = "## 今日记忆\n" + "\n".join(
                f"- {mem.content}" for mem in memory_context.daily_memories[:10]
            )
            messages.append(Message(
                role="system",
                content=daily_content
            ))
        
        if memory_context.working_memory:
            for key, value in memory_context.working_memory.items():
                messages.append(Message(
                    role="system",
                    content=f"[工作记忆] {key}: {value}"
                ))
        
        if memory_context.relevant_memories:
            for mem in memory_context.relevant_memories[:5]:
                messages.append(Message(
                    role="system",
                    content=f"[相关记忆] {mem.content}"
                ))
        
        messages.append(Message(role="user", content=message))
        
        return messages
    
    def _get_tool_definitions(self) -> List[ToolDefinition]:
        if self._tool_definitions_cache is None:
            self._tool_definitions_cache = self.tools.get_tool_definitions()
        return self._tool_definitions_cache
    
    def _sanitize_error_message(self, error: str) -> str:
        sensitive_patterns = [
            (r'api[_-]?key[=:]\s*\S+', 'api_key=***'),
            (r'token[=:]\s*\S+', 'token=***'),
            (r'password[=:]\s*\S+', 'password=***'),
            (r'secret[=:]\s*\S+', 'secret=***'),
            (r'[A-Za-z]:\\[^\s]+', '[PATH]'),
            (r'/home/[^\s]+', '[PATH]'),
            (r'/var/[^\s]+', '[PATH]'),
        ]
        sanitized = error
        for pattern, replacement in sensitive_patterns:
            sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
        return sanitized
    
    async def _execute_llm_tool(self, tool_name: str, parameters: Dict[str, Any]) -> str:
        safe_params = self._sanitize_tool_params(tool_name, parameters)
        log_info("Agent", "Executing tool", {"tool": tool_name, "params": safe_params})
        
        try:
            result = await self.tool_executor.execute(tool_name, parameters)
            return str(result)
        except Exception as e:
            error_msg = self._sanitize_error_message(str(e))
            log_error("Agent", "Tool execution failed", {"tool": tool_name, "error": error_msg})
            return f"工具执行失败: {error_msg}"
    
    def _sanitize_tool_params(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        sensitive_tools = {
            "file_write": ["content"],
            "file_read": ["content"],
        }
        
        if tool_name in sensitive_tools:
            safe_params = {}
            for key, value in parameters.items():
                if key in sensitive_tools[tool_name]:
                    if isinstance(value, str):
                        safe_params[key] = f"[已省略，共{len(value)}字符]"
                    else:
                        safe_params[key] = "[已省略]"
                else:
                    safe_params[key] = value
            return safe_params
        
        return parameters
    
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
                
                if rec.route:
                    distance_km = rec.route.distance / 1000
                    duration_min = rec.route.duration / 60
                    result_lines.append(f"   步行: {distance_km:.1f}公里，约{duration_min:.0f}分钟")
                
                result_lines.append(f"   综合评分: {rec.score:.1f}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            await self._save_conversation(chat_id, message, result)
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
            await self._save_conversation(chat_id, message, result)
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
            await self._save_conversation(chat_id, message, result)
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
            await self._save_conversation(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Spa search failed", {"error": str(e)})
            return f"搜索洗浴按摩场所时出错: {str(e)}"
    
    async def _handle_cafe_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        log_info("Agent", "Handling cafe command", {"location": self.user_location})
        
        try:
            pois = await self.amap_client.search_cafes(self.user_location, radius=3000, limit=10)
            
            if not pois:
                return "附近3公里内没有找到咖啡馆。"
            
            sorted_pois = sorted(
                [p for p in pois if p.rating],
                key=lambda x: x.rating or 0,
                reverse=True
            )[:8]
            
            if not sorted_pois:
                sorted_pois = pois[:8]
            
            result_lines = ["☕ 附近咖啡馆推荐："]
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
                
                tags = []
                if poi.rating and poi.rating >= 4.5:
                    tags.append("口碑极佳")
                elif poi.rating and poi.rating >= 4.0:
                    tags.append("评价不错")
                if poi.cost:
                    if poi.cost <= 20:
                        tags.append("平价实惠")
                    elif poi.cost <= 40:
                        tags.append("价格适中")
                    else:
                        tags.append("精品咖啡")
                
                if tags:
                    result_lines.append(f"   标签: {'，'.join(tags)}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            await self._save_conversation(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Cafe search failed", {"error": str(e)})
            return f"搜索咖啡馆时出错: {str(e)}"
    
    async def _save_conversation(self, chat_id: str, user_msg: str, assistant_msg: str):
        pass
    
    async def _execute_command_force(self, message: str, context: list[str], chat_id: str) -> str:
        if not self.command_engine:
            return "指令引擎未初始化"
        
        parts = message.split(maxsplit=1)
        cmd_name = parts[0][1:].lower()
        args = parts[1] if len(parts) > 1 else ""
        
        try:
            if cmd_name in ["删除文件", "rm", "delete", "del"]:
                return await self._handle_delete_file(args)
            
            if cmd_name in ["关机", "shutdown"]:
                if self.system_control:
                    return await self.system_control.shutdown()
                return "系统控制服务未初始化"
            
            if cmd_name in ["重启", "restart"]:
                if self.system_control:
                    return await self.system_control.restart()
                return "系统控制服务未初始化"
            
            return f"未知指令: {cmd_name}"
            
        except Exception as e:
            log_error("Agent", f"Failed to execute command: {e}")
            return f"执行失败: {str(e)}"
    
    async def _handle_delete_file(self, args: str) -> str:
        if not self.file_manager:
            return "文件管理服务未初始化"
        
        path = args.strip()
        if not path:
            return "请提供要删除的文件路径"
        
        return await self.file_manager.delete_file(path)
