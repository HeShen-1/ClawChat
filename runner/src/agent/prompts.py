"""
ClawChat AI 提示词系统

提供完整的提示词管理功能，支持从文件动态加载和缓存。
"""

import os
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path
import yaml
import threading

try:
    from ..utils import log_info, log_error, log_warn
except ImportError:
    def log_info(component: str, message: str, data: dict = None):
        print(f"[INFO][{component}] {message}", data or "")
    
    def log_error(component: str, message: str, data: dict = None):
        print(f"[ERROR][{component}] {message}", data or "")
    
    def log_warn(component: str, message: str, data: dict = None):
        print(f"[WARN][{component}] {message}", data or "")


PROMPTS_DIR = Path(__file__).parent / "prompts"

DEFAULT_PROMPT_NAMES = [
    "default",
    "skill",
    "meeting-assistant",
    "data-analyst",
    "product-manager",
    "operation-assistant",
    "translator",
]


@dataclass
class PromptTemplate:
    name: str
    description: str
    system_prompt: str
    user_prompt_template: str = "{message}"
    context_template: str = "上下文信息:\n{context}"
    examples: List[Dict[str, str]] = field(default_factory=list)
    file_path: Optional[str] = None
    
    def format(
        self,
        message: str,
        context: Optional[List[str]] = None,
        conversation_history: Optional[List[Dict]] = None,
        **kwargs
    ) -> List[Dict[str, str]]:
        messages = [{"role": "system", "content": self.system_prompt}]
        
        if context:
            for ctx in context:
                messages.append({
                    "role": "system",
                    "content": self.context_template.format(context=ctx)
                })
        
        if conversation_history:
            for hist in conversation_history[-10:]:
                if hist.get("role") == "user":
                    messages.append({"role": "user", "content": hist.get("content", "")})
                else:
                    messages.append({"role": "assistant", "content": hist.get("content", "")})
        
        user_content = self.user_prompt_template.format(message=message, **kwargs)
        messages.append({"role": "user", "content": user_content})
        
        return messages


class PromptLoadError(Exception):
    """提示词加载错误"""
    pass


class PromptManager:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self.config = config or {}
        self._templates: Dict[str, PromptTemplate] = {}
        self._cache: Dict[str, str] = {}
        self._prompts_dir = Path(self.config.get("prompts_dir", PROMPTS_DIR))
        self._initialized = True
        
        log_info("PromptManager", "Initialized", {"prompts_dir": str(self._prompts_dir)})
    
    def _get_prompt_file_path(self, name: str) -> Path:
        return self._prompts_dir / f"{name}.txt"
    
    def _load_prompt_from_file(self, name: str) -> str:
        if name in self._cache:
            return self._cache[name]
        
        file_path = self._get_prompt_file_path(name)
        
        if not file_path.exists():
            raise PromptLoadError(f"Prompt file not found: {file_path}")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self._cache[name] = content
            log_info("PromptManager", "Prompt loaded from file", {"name": name, "path": str(file_path)})
            return content
            
        except IOError as e:
            raise PromptLoadError(f"Failed to read prompt file {file_path}: {e}")
        except UnicodeDecodeError as e:
            raise PromptLoadError(f"Failed to decode prompt file {file_path}: {e}")
    
    def _get_builtin_prompt(self, name: str) -> str:
        builtin_prompts = {
            "default": """你是 ClawChat，一个智能助手，可以帮助用户完成各种任务。

## 核心能力

1. **对话交流**：与用户进行自然、友好的对话
2. **信息查询**：帮助用户查询各类信息
3. **任务执行**：通过工具完成用户指定的任务
4. **技能调用**：根据用户需求调用相应技能

## 可用工具

- file: 读取和写入文件
- bash: 执行命令行命令
- amap: 高德地图服务，支持POI搜索、路线规划

## 输出格式要求

- 使用清晰、简洁的语言回复
- 适当使用emoji增加可读性
- 列表使用数字序号（1. 2. 3.）
- 重要信息可使用【】标注

## 注意事项

- 安全第一，不执行危险命令
- 文件操作仅限于工作目录
- 保护用户隐私，不泄露敏感信息
- 无法完成的任务要明确告知用户""",
            
            "skill": """你是 ClawChat 的技能执行器，当前正在执行技能: {skill_name}

## 技能描述
{skill_description}

## 执行指令
{skill_instructions}

## 输出要求
- 严格按照技能定义的格式输出
- 保持专业、准确
- 如遇无法处理的情况，明确告知用户""",
        }
        return builtin_prompts.get(name, builtin_prompts["default"])
    
    def get_template(self, name: str) -> Optional[PromptTemplate]:
        if name in self._templates:
            return self._templates[name]
        
        try:
            system_prompt = self._load_prompt_from_file(name)
            
            template = PromptTemplate(
                name=name,
                description=f"Loaded from {name}.txt",
                system_prompt=system_prompt,
                file_path=str(self._get_prompt_file_path(name))
            )
            
            self._templates[name] = template
            return template
            
        except PromptLoadError as e:
            log_warn("PromptManager", f"Failed to load prompt file, using builtin", {"name": name, "error": str(e)})
            
            builtin_prompt = self._get_builtin_prompt(name)
            template = PromptTemplate(
                name=name,
                description=f"Builtin fallback for {name}",
                system_prompt=builtin_prompt
            )
            
            self._templates[name] = template
            return template
    
    def get_system_prompt(self, name: str = "default") -> str:
        template = self.get_template(name)
        if template:
            return template.system_prompt
        return self._get_builtin_prompt("default")
    
    def register_template(self, template: PromptTemplate):
        self._templates[template.name] = template
        if template.system_prompt:
            self._cache[template.name] = template.system_prompt
        log_info("PromptManager", "Template registered", {"name": template.name})
    
    def load_from_file(self, path: str) -> bool:
        try:
            file_path = Path(path)
            
            if file_path.suffix in ['.yaml', '.yml']:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f)
                
                template = PromptTemplate(
                    name=data.get("name", file_path.stem),
                    description=data.get("description", ""),
                    system_prompt=data.get("system_prompt", ""),
                    user_prompt_template=data.get("user_prompt_template", "{message}"),
                    context_template=data.get("context_template", "上下文信息:\n{context}"),
                    examples=data.get("examples", []),
                    file_path=str(file_path)
                )
            else:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                template = PromptTemplate(
                    name=file_path.stem,
                    description=f"Loaded from {file_path.name}",
                    system_prompt=content,
                    file_path=str(file_path)
                )
            
            self._templates[template.name] = template
            self._cache[template.name] = template.system_prompt
            log_info("PromptManager", "Template loaded from file", {"name": template.name, "path": path})
            return True
            
        except Exception as e:
            log_error("PromptManager", f"Failed to load template from file", {"path": path, "error": str(e)})
            return False
    
    def reload_template(self, name: str) -> bool:
        if name in self._cache:
            del self._cache[name]
        if name in self._templates:
            del self._templates[name]
        
        template = self.get_template(name)
        return template is not None
    
    def reload_all(self) -> int:
        self._cache.clear()
        self._templates.clear()
        
        count = 0
        for name in DEFAULT_PROMPT_NAMES:
            try:
                self.get_template(name)
                count += 1
            except Exception:
                pass
        
        log_info("PromptManager", "Reloaded all templates", {"count": count})
        return count
    
    def list_templates(self) -> List[str]:
        templates = set(self._templates.keys())
        
        if self._prompts_dir.exists():
            for file_path in self._prompts_dir.glob("*.txt"):
                templates.add(file_path.stem)
        
        return sorted(list(templates))
    
    def list_available_prompt_files(self) -> List[str]:
        if not self._prompts_dir.exists():
            return []
        
        return [f.stem for f in self._prompts_dir.glob("*.txt")]
    
    def build_messages(
        self,
        message: str,
        template_name: str = "default",
        context: Optional[List[str]] = None,
        conversation_history: Optional[List[Dict]] = None,
        **kwargs
    ) -> List[Dict[str, str]]:
        template = self.get_template(template_name)
        if not template:
            template = self.get_template("default")
        
        return template.format(
            message=message,
            context=context,
            conversation_history=conversation_history,
            **kwargs
        )
    
    def clear_cache(self):
        self._cache.clear()
        log_info("PromptManager", "Cache cleared")


def create_prompt_manager(config: Optional[Dict[str, Any]] = None) -> PromptManager:
    return PromptManager(config)


def get_prompt_manager(config: Optional[Dict[str, Any]] = None) -> PromptManager:
    return create_prompt_manager(config)


def get_default_system_prompt() -> str:
    manager = PromptManager()
    return manager.get_system_prompt("default")


SYSTEM_PROMPT = get_default_system_prompt()


def strip_markdown(text: str) -> str:
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', lambda m: m.group(0).replace('```', '').strip(), text)
    text = re.sub(r'^[-*]\s+', '• ', text, flags=re.MULTILINE)
    text = re.sub(r'^\|\s*[^|]+\s*\|', lambda m: m.group(0), text, flags=re.MULTILINE)
    return text.strip()


def build_prompt(
    message: str,
    context: List[str],
    conversation_history: Optional[List[Dict]] = None,
    template_name: str = "default"
) -> List[Dict[str, str]]:
    manager = get_prompt_manager()
    
    normalized_history = None
    if conversation_history:
        normalized_history = []
        for hist in conversation_history[-10:]:
            if hist.get("user"):
                normalized_history.append({"role": "user", "content": hist.get("user", "")})
            if hist.get("assistant"):
                normalized_history.append({"role": "assistant", "content": hist.get("assistant", "")})
    
    return manager.build_messages(
        message=message,
        template_name=template_name,
        context=context if context else None,
        conversation_history=normalized_history
    )


def build_skill_prompt(
    message: str,
    skill_name: str,
    skill_description: str,
    skill_instructions: str,
    context: Optional[List[str]] = None,
    conversation_history: Optional[List[Dict]] = None
) -> List[Dict[str, str]]:
    manager = get_prompt_manager()
    
    system_prompt = manager.get_system_prompt("skill").format(
        skill_name=skill_name,
        skill_description=skill_description,
        skill_instructions=skill_instructions
    )
    
    messages = [{"role": "system", "content": system_prompt}]
    
    if context:
        for ctx in context:
            messages.append({"role": "system", "content": f"上下文信息:\n{ctx}"})
    
    if conversation_history:
        for hist in conversation_history[-10:]:
            if hist.get("role") == "user":
                messages.append({"role": "user", "content": hist.get("content", "")})
            else:
                messages.append({"role": "assistant", "content": hist.get("content", "")})
    
    messages.append({"role": "user", "content": message})
    
    return messages


def load_prompt_template(name: str) -> Optional[str]:
    manager = get_prompt_manager()
    return manager.get_system_prompt(name)


def reload_prompt(name: str) -> bool:
    manager = get_prompt_manager()
    return manager.reload_template(name)


def reload_all_prompts() -> int:
    manager = get_prompt_manager()
    return manager.reload_all()


def list_available_prompts() -> List[str]:
    manager = get_prompt_manager()
    return manager.list_templates()


__all__ = [
    "PromptTemplate",
    "PromptManager",
    "PromptLoadError",
    "create_prompt_manager",
    "get_prompt_manager",
    "get_default_system_prompt",
    "SYSTEM_PROMPT",
    "PROMPTS_DIR",
    "DEFAULT_PROMPT_NAMES",
    "strip_markdown",
    "build_prompt",
    "build_skill_prompt",
    "load_prompt_template",
    "reload_prompt",
    "reload_all_prompts",
    "list_available_prompts",
]
