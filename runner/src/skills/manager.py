from pathlib import Path
from typing import Optional
from datetime import datetime
import asyncio

from .loader import SkillLoader
from .parser import SkillParser
from .executor import SkillExecutor
from .types import (
    Skill, 
    SkillMetadata, 
    SkillTriggerType,
    SkillExecutionContext,
    SkillResult
)
from ..tools.executor import ToolExecutor
from ..utils import log_info


class SkillManager:
    def __init__(
        self,
        llm_gateway,
        tool_executor: Optional[ToolExecutor] = None,
        auto_reload: bool = True,
        reload_interval: int = 60
    ):
        self.loader = SkillLoader(SkillParser())
        self.executor = SkillExecutor(llm_gateway, tool_executor)
        
        self._skills: dict[str, Skill] = {}
        self._command_index: dict[str, str] = {}
        self._keyword_index: list[tuple[str, str]] = []
        
        self._auto_reload = auto_reload
        self._reload_interval = reload_interval
        self._reload_task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        if self._auto_reload:
            self._reload_task = asyncio.create_task(
                self._auto_reload_loop()
            )
    
    async def stop(self) -> None:
        if self._reload_task:
            self._reload_task.cancel()
            try:
                await self._reload_task
            except asyncio.CancelledError:
                pass
    
    def load_skills(self, paths: list) -> int:
        skills = self.loader.load_skills_from_paths(paths)
        
        for skill in skills:
            self._register_skill(skill)
            log_info("SkillManager", f"Skill registered", {"name": skill.name, "triggers": len(skill.triggers)})
        
        return len(skills)
    
    def load_skill(self, path) -> Optional[Skill]:
        skill = self.loader.load_skill(Path(path))
        
        if skill:
            self._register_skill(skill)
        
        return skill
    
    def _register_skill(self, skill: Skill) -> None:
        self._skills[skill.name] = skill
        
        for trigger in skill.triggers:
            if trigger.type == SkillTriggerType.COMMAND:
                self._command_index[trigger.pattern] = skill.name
            elif trigger.type == SkillTriggerType.KEYWORD:
                self._keyword_index.append((trigger.pattern.lower(), skill.name))
    
    def unload_skill(self, name: str) -> bool:
        if name not in self._skills:
            return False
        
        skill = self._skills[name]
        
        for trigger in skill.triggers:
            if trigger.type == SkillTriggerType.COMMAND:
                self._command_index.pop(trigger.pattern, None)
        
        self._keyword_index = [
            (kw, sn) for kw, sn in self._keyword_index
            if sn != name
        ]
        
        del self._skills[name]
        
        if skill.source_path:
            self.loader.unload_skill(skill.source_path)
        
        return True
    
    def reload_skill(self, name: str) -> Optional[Skill]:
        if name not in self._skills:
            return None
        
        skill = self._skills[name]
        
        if not skill.source_path:
            return None
        
        self.unload_skill(name)
        return self.load_skill(skill.source_path)
    
    def get_skill(self, name: str) -> Optional[Skill]:
        return self._skills.get(name)
    
    def get_all_skills(self) -> list[Skill]:
        return list(self._skills.values())
    
    def get_available_skills(self) -> list[SkillMetadata]:
        return [
            skill.metadata for skill in self._skills.values()
            if skill.metadata.enabled
        ]
    
    def match_skill(self, text: str) -> Optional[Skill]:
        text_lower = text.lower()
        
        for cmd_pattern, skill_name in self._command_index.items():
            if text_lower.startswith(cmd_pattern.lower()):
                return self._skills.get(skill_name)
        
        for keyword, skill_name in self._keyword_index:
            if keyword in text_lower:
                return self._skills.get(skill_name)
        
        for skill in self._skills.values():
            if skill.matches(text):
                return skill
        
        return None
    
    async def execute_skill(
        self,
        skill_id: str = None,
        name: str = None,
        message: str = "",
        context: dict = None
    ) -> SkillResult:
        skill_name = skill_id or name
        skill = self.get_skill(skill_name)
        
        if not skill:
            return SkillResult(
                success=False,
                response="",
                error=f"Skill not found: {skill_name}"
            )
        
        if not skill.metadata.enabled:
            return SkillResult(
                success=False,
                response="",
                error=f"Skill is disabled: {skill_name}"
            )
        
        execution_context = SkillExecutionContext(
            skill=skill,
            user_message=message,
            chat_id=context.get("chat_id", "default") if context else "default",
            user_id=context.get("chat_id", "default") if context else "default",
            platform=context.get("platform", "qq") if context else "qq",
            variables=context or {},
            conversation_history=context.get("conversation_history", []) if context else []
        )
        
        return await self.executor.execute(skill, execution_context)
    
    async def execute_matching_skill(
        self,
        text: str,
        context: SkillExecutionContext
    ) -> tuple[Optional[Skill], SkillResult]:
        skill = self.match_skill(text)
        
        if not skill:
            return None, SkillResult(
                success=False,
                response="",
                error="No matching skill found"
            )
        
        result = await self.execute_skill(skill.name, context)
        return skill, result
    
    def get_skills_prompt_section(self) -> str:
        if not self._skills:
            return ""
        
        sections = ["# 可用 Skills\n"]
        
        for skill in sorted(
            self._skills.values(),
            key=lambda s: s.metadata.priority.value,
            reverse=True
        ):
            if skill.metadata.enabled:
                sections.append(skill.to_prompt_section())
                sections.append("")
        
        return "\n".join(sections)
    
    async def _auto_reload_loop(self) -> None:
        while True:
            await asyncio.sleep(self._reload_interval)
            
            updated = self.loader.check_for_updates()
            for path in updated:
                skill = self.loader.reload_skill(Path(path))
                if skill:
                    self._register_skill(skill)


__all__ = ["SkillManager"]
