"""
指令解析引擎 - 实现指令的解析、验证、路由和执行
"""

import re
import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Union, Awaitable
from datetime import datetime

from ..utils import log_info, log_error, log_warning


class CommandCategory(Enum):
    """指令分类"""
    SYSTEM = "system"           # 系统控制
    FILE = "file"               # 文件管理
    INFO = "info"               # 信息查询
    AUTOMATION = "automation"   # 自动化任务
    MEDIA = "media"             # 多媒体控制
    NETWORK = "network"         # 网络操作
    LIFE_SERVICE = "life_service"  # 生活服务
    AI = "ai"                   # AI对话
    CUSTOM = "custom"           # 自定义指令


class ParameterType(Enum):
    """参数类型"""
    STRING = auto()
    INTEGER = auto()
    FLOAT = auto()
    BOOLEAN = auto()
    CHOICE = auto()             # 选项类型
    PATH = auto()               # 文件路径
    URL = auto()                # URL类型
    DATETIME = auto()           # 日期时间


@dataclass
class Parameter:
    """指令参数定义"""
    name: str
    description: str
    type: ParameterType = ParameterType.STRING
    required: bool = True
    default: Any = None
    choices: Optional[List[str]] = None  # 选项类型的可选值
    validator: Optional[Callable[[Any], bool]] = None


@dataclass
class CommandDefinition:
    """指令定义"""
    name: str                           # 主指令名
    aliases: List[str] = field(default_factory=list)  # 别名
    description: str = ""               # 描述
    category: CommandCategory = CommandCategory.CUSTOM
    parameters: List[Parameter] = field(default_factory=list)
    permissions: List[str] = field(default_factory=list)  # 所需权限
    handler: Optional[Callable[..., Awaitable[str]]] = None
    middlewares: List[Callable] = field(default_factory=list)
    is_dangerous: bool = False          # 是否为危险操作（需二次确认）
    timeout: int = 30                   # 执行超时（秒）


@dataclass
class ParsedCommand:
    """解析后的指令"""
    name: str
    raw_text: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    flags: Dict[str, bool] = field(default_factory=dict)


@dataclass
class CommandResult:
    """
    指令执行结果
    
    状态类型：
    - success=True: 执行成功
    - success=False + is_command=True: 执行失败/错误
    - success=False + is_command=False: 不是指令格式
    """
    success: bool
    message: str
    data: Optional[Any] = None
    execution_time: float = 0.0
    error: Optional[str] = None
    need_confirm: bool = False          # 是否需要二次确认
    confirm_prompt: Optional[str] = None
    is_command: bool = True             # 是否为指令（False表示不是指令格式）

    @classmethod
    def ok(cls, message: str, data: Any = None, execution_time: float = 0.0) -> "CommandResult":
        """成功结果"""
        return cls(success=True, message=message, data=data, execution_time=execution_time)
    
    @classmethod
    def error(cls, message: str, error: Optional[str] = None) -> "CommandResult":
        """错误结果"""
        return cls(success=False, message=message, error=error or message)
    
    @classmethod
    def confirm(cls, prompt: str) -> "CommandResult":
        """需要确认的结果"""
        return cls(success=False, message=prompt, need_confirm=True, confirm_prompt=prompt)
    
    @classmethod
    def not_command(cls) -> "CommandResult":
        """
        不是指令格式
        
        用于表示输入文本不是指令格式，调用方应将其作为普通消息处理
        """
        return cls(success=False, message="", is_command=False)
    
    def is_not_command(self) -> bool:
        """检查是否为非指令"""
        return not self.is_command


@dataclass
class ExecutionContext:
    """执行上下文"""
    user_id: str
    user_name: str
    platform: str                      # 平台标识 (qq/wecom/feishu)
    chat_id: str
    chat_type: str                     # private/group/channel
    timestamp: datetime
    raw_message: Any                   # 原始消息对象
    session_id: str                    # 会话ID，用于状态保持


class CommandRegistry:
    """
    指令注册表
    
    管理所有可用指令，支持按名称和别名查找
    """
    
    def __init__(self):
        self._commands: Dict[str, CommandDefinition] = {}
        self._aliases: Dict[str, str] = {}  # 别名 -> 主名称映射
        self._categories: Dict[CommandCategory, List[str]] = {
            cat: [] for cat in CommandCategory
        }
    
    def register(self, command: CommandDefinition) -> None:
        """
        注册指令
        
        Args:
            command: 指令定义
        """
        name = command.name
        
        # 注册主名称
        self._commands[name] = command
        self._categories[command.category].append(name)
        
        # 注册别名
        for alias in command.aliases:
            if alias in self._aliases and self._aliases[alias] != name:
                log_warning("CommandRegistry", f"Alias '{alias}' already registered to '{self._aliases[alias]}', overwriting")
            self._aliases[alias] = name
        
        log_info("CommandRegistry", f"Command registered", {
            "name": name,
            "aliases": command.aliases,
            "category": command.category.value
        })
    
    def unregister(self, name: str) -> Optional[CommandDefinition]:
        """注销指令"""
        if name not in self._commands:
            return None
        
        command = self._commands.pop(name)
        
        # 清理别名
        for alias in command.aliases:
            if self._aliases.get(alias) == name:
                del self._aliases[alias]
        
        # 清理分类
        if name in self._categories[command.category]:
            self._categories[command.category].remove(name)
        
        log_info("CommandRegistry", f"Command unregistered", {"name": name})
        return command
    
    def get(self, name_or_alias: str) -> Optional[CommandDefinition]:
        """
        获取指令定义
        
        支持通过主名称或别名查找
        """
        # 先作为主名称查找
        if name_or_alias in self._commands:
            return self._commands[name_or_alias]
        
        # 再作为别名查找
        if name_or_alias in self._aliases:
            main_name = self._aliases[name_or_alias]
            return self._commands.get(main_name)
        
        return None
    
    def list_commands(self, category: Optional[CommandCategory] = None) -> List[CommandDefinition]:
        """
        列出指令
        
        Args:
            category: 指定分类，None表示所有
        """
        if category:
            return [self._commands[name] for name in self._categories.get(category, [])]
        return list(self._commands.values())
    
    def get_categories(self) -> Dict[CommandCategory, List[CommandDefinition]]:
        """按分类获取指令"""
        return {
            cat: [self._commands[name] for name in names]
            for cat, names in self._categories.items()
            if names
        }
    
    def get_help_text(self, category: Optional[CommandCategory] = None) -> str:
        """生成帮助文本"""
        lines = ["可用指令列表：", ""]
        
        categories = self.get_categories()
        
        for cat, commands in categories.items():
            if category and cat != category:
                continue
            
            if not commands:
                continue
            
            cat_names = {
                CommandCategory.SYSTEM: "系统控制",
                CommandCategory.FILE: "文件管理",
                CommandCategory.INFO: "信息查询",
                CommandCategory.AUTOMATION: "自动化任务",
                CommandCategory.MEDIA: "多媒体控制",
                CommandCategory.NETWORK: "网络操作",
                CommandCategory.LIFE_SERVICE: "生活服务",
                CommandCategory.AI: "AI对话",
                CommandCategory.CUSTOM: "其他"
            }
            
            lines.append(f"【{cat_names.get(cat, cat.value)}】")
            
            for cmd in commands:
                alias_str = f" (别名: {', '.join(cmd.aliases)})" if cmd.aliases else ""
                lines.append(f"  /{cmd.name}{alias_str} - {cmd.description}")
            
            lines.append("")
        
        return "\n".join(lines)


class CommandParser:
    """
    指令解析器
    
    将用户输入解析为结构化指令
    """
    
    def __init__(self, prefix: str = "/"):
        self.prefix = prefix
        self._parameter_pattern = re.compile(r'--(\w+)\s+([^\s]+)|--(\w+)|-(\w)')
    
    def parse(self, text: str, registry: CommandRegistry) -> Optional[ParsedCommand]:
        """
        解析指令
        
        支持格式：
        - /command arg1 arg2
        - /command --param value
        - /command -f (flag)
        """
        text = text.strip()
        
        # 检查前缀
        if not text.startswith(self.prefix):
            return None
        
        # 移除前缀
        text = text[len(self.prefix):]
        
        # 分割指令名和参数
        parts = text.split(maxsplit=1)
        if not parts:
            return None
        
        command_name = parts[0].lower()
        args_text = parts[1] if len(parts) > 1 else ""
        
        # 解析参数
        parameters = {}
        flags = {}
        positional_args = []
        
        # 提取 --param value 和 --flag 格式
        remaining = args_text
        for match in self._parameter_pattern.finditer(args_text):
            if match.group(1):  # --param value
                parameters[match.group(1)] = match.group(2)
                remaining = remaining.replace(match.group(0), "")
            elif match.group(3):  # --flag
                flags[match.group(3)] = True
                remaining = remaining.replace(match.group(0), "")
            elif match.group(4):  # -f
                flags[match.group(4)] = True
                remaining = remaining.replace(match.group(0), "")
        
        # 剩余部分作为位置参数
        positional_args = remaining.strip().split() if remaining.strip() else []
        
        return ParsedCommand(
            name=command_name,
            raw_text=text,
            parameters=parameters,
            flags=flags
        )
    
    def validate_parameters(self, parsed: ParsedCommand, definition: CommandDefinition) -> Optional[str]:
        """
        验证参数
        
        Returns:
            错误信息，验证通过返回None
        """
        # 检查必需参数
        for param in definition.parameters:
            if param.required and param.name not in parsed.parameters:
                # 尝试从位置参数获取
                if not parsed.parameters and param.type != ParameterType.BOOLEAN:
                    return f"缺少必需参数: {param.name} ({param.description})"
        
        # 验证参数类型
        for name, value in parsed.parameters.items():
            param_def = next((p for p in definition.parameters if p.name == name), None)
            if param_def:
                # 类型验证
                if param_def.type == ParameterType.INTEGER:
                    try:
                        int(value)
                    except ValueError:
                        return f"参数 {name} 必须是整数"
                
                elif param_def.type == ParameterType.FLOAT:
                    try:
                        float(value)
                    except ValueError:
                        return f"参数 {name} 必须是数字"
                
                elif param_def.type == ParameterType.CHOICE:
                    if param_def.choices and value not in param_def.choices:
                        return f"参数 {name} 必须是以下之一: {', '.join(param_def.choices)}"
                
                # 自定义验证器
                if param_def.validator and not param_def.validator(value):
                    return f"参数 {name} 验证失败"
        
        return None


class CommandExecutor:
    """
    指令执行器
    
    负责执行指令并处理超时、异常等情况
    """
    
    async def execute(
        self,
        command: CommandDefinition,
        parsed: ParsedCommand,
        context: ExecutionContext
    ) -> CommandResult:
        """
        执行指令
        
        Args:
            command: 指令定义
            parsed: 解析后的指令
            context: 执行上下文
        """
        if not command.handler:
            return CommandResult.error("指令未配置处理函数")
        
        start_time = datetime.now()
        
        try:
            # 构建参数
            kwargs = {
                "context": context,
                **parsed.parameters,
                **{f"flag_{k}": v for k, v in parsed.flags.items()}
            }
            
            # 添加位置参数
            remaining = parsed.raw_text[len(parsed.name):].strip()
            if remaining:
                kwargs["args"] = remaining
            
            # 设置超时执行
            result = await asyncio.wait_for(
                command.handler(**kwargs),
                timeout=command.timeout
            )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            # 处理返回值
            if isinstance(result, CommandResult):
                result.execution_time = execution_time
                return result
            elif isinstance(result, str):
                return CommandResult.ok(result, execution_time=execution_time)
            else:
                return CommandResult.ok(str(result), result, execution_time)
                
        except asyncio.TimeoutError:
            return CommandResult.error(f"指令执行超时（{command.timeout}秒）")
        except Exception as e:
            log_error("CommandExecutor", f"Command execution failed: {command.name}", {"error": str(e)})
            return CommandResult.error(f"执行出错: {str(e)}", str(e))


class CommandEngine:
    """
    指令引擎 - 核心协调器
    
    整合解析、验证、执行全流程
    """
    
    def __init__(self):
        self.registry = CommandRegistry()
        self.parser = CommandParser()
        self.executor = CommandExecutor()
        self.permission_validator = None  # 外部注入
    
    def set_permission_validator(self, validator: "PermissionValidator"):
        """设置权限验证器"""
        self.permission_validator = validator
    
    def register_command(self, command: CommandDefinition) -> None:
        """注册指令"""
        self.registry.register(command)
    
    def register_commands(self, commands: List[CommandDefinition]) -> None:
        """批量注册指令"""
        for command in commands:
            self.register_command(command)
    
    async def process(self, text: str, context: ExecutionContext) -> CommandResult:
        """
        处理用户输入
        
        完整流程：解析 -> 查找 -> 验证权限 -> 验证参数 -> 执行
        """
        # 1. 解析指令
        parsed = self.parser.parse(text, self.registry)
        if not parsed:
            return CommandResult.not_command()
        
        # 2. 查找指令定义
        definition = self.registry.get(parsed.name)
        if not definition:
            return CommandResult.error(f"未知指令: {parsed.name}")
        
        # 3. 权限验证
        if self.permission_validator:
            has_permission = await self.permission_validator.validate(
                definition.permissions,
                context
            )
            if not has_permission:
                return CommandResult.error("权限不足，无法执行此指令")
        
        # 4. 危险操作确认
        if definition.is_dangerous:
            return CommandResult.confirm(
                f"⚠️ 危险操作确认\n"
                f"指令: /{definition.name}\n"
                f"描述: {definition.description}\n"
                f"发送 /确认 执行，/取消 放弃"
            )
        
        # 5. 验证参数
        validation_error = self.parser.validate_parameters(parsed, definition)
        if validation_error:
            return CommandResult.error(validation_error)
        
        # 6. 执行指令
        return await self.executor.execute(definition, parsed, context)
    
    def get_help(self, category: Optional[CommandCategory] = None) -> str:
        """获取帮助信息"""
        return self.registry.get_help_text(category)
