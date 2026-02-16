from .manager import SkillManager
from .loader import SkillLoader
from .parser import SkillParser
from .executor import SkillExecutor
from .types import (
    Skill,
    SkillMetadata,
    SkillTrigger,
    SkillTriggerType,
    SkillPriority,
    SkillExecutionContext,
    SkillResult
)


def create_skill_manager(config: dict = None) -> SkillManager:
    config = config or {}
    manager = SkillManager(
        llm_gateway=config.get("llm_gateway"),
        tool_executor=config.get("tool_executor"),
        auto_reload=config.get("auto_reload", True)
    )
    
    skill_paths = config.get("skill_paths", [])
    if skill_paths:
        manager.load_skills(skill_paths)
    
    return manager


__all__ = [
    "SkillManager",
    "SkillLoader",
    "SkillParser",
    "SkillExecutor",
    "Skill",
    "SkillMetadata",
    "SkillTrigger",
    "SkillTriggerType",
    "SkillPriority",
    "SkillExecutionContext",
    "SkillResult",
    "create_skill_manager",
]
