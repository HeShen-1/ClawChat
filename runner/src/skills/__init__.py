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
from ..utils import log_info


def create_skill_manager(config: dict = None) -> SkillManager:
    config = config or {}
    from pathlib import Path
    
    manager = SkillManager(
        llm_gateway=config.get("llm_gateway"),
        tool_executor=config.get("tool_executor"),
        auto_reload=config.get("auto_reload", True)
    )
    
    skill_paths = config.get("skill_paths", [])
    absolute_paths = []
    
    for path in skill_paths:
        p = Path(path)
        if not p.is_absolute():
            p = Path.cwd() / p
        if p.exists():
            absolute_paths.append(str(p.resolve()))
        else:
            log_info("Skills", f"Skill path not found: {path}")
    
    if absolute_paths:
        count = manager.load_skills(absolute_paths)
        log_info("Skills", f"Loaded {count} skills", {"paths": absolute_paths})
    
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
