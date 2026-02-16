from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime
from enum import Enum
from pathlib import Path


class SkillTriggerType(Enum):
    COMMAND = "command"
    KEYWORD = "keyword"
    INTENT = "intent"
    MANUAL = "manual"


class SkillPriority(Enum):
    LOW = 1
    NORMAL = 5
    HIGH = 10
    CRITICAL = 100


@dataclass
class SkillTrigger:
    type: SkillTriggerType
    pattern: str
    case_sensitive: bool = False
    
    def matches(self, text: str) -> bool:
        import re
        
        check_text = text if self.case_sensitive else text.lower()
        pattern = self.pattern if self.case_sensitive else self.pattern.lower()
        
        if self.type == SkillTriggerType.COMMAND:
            return check_text.startswith(pattern)
        elif self.type == SkillTriggerType.KEYWORD:
            return pattern in check_text
        elif self.type == SkillTriggerType.INTENT:
            return bool(re.search(pattern, check_text, re.IGNORECASE))
        
        return False


@dataclass
class SkillMetadata:
    name: str
    version: str = "1.0.0"
    description: str = ""
    author: str = ""
    tags: list[str] = field(default_factory=list)
    priority: SkillPriority = SkillPriority.NORMAL
    enabled: bool = True
    requires_tools: list[str] = field(default_factory=list)
    requires_confirmation: bool = False
    max_execution_time: int = 60


@dataclass
class Skill:
    metadata: SkillMetadata
    triggers: list[SkillTrigger] = field(default_factory=list)
    instructions: str = ""
    examples: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    source_path: Optional[Path] = None
    loaded_at: datetime = field(default_factory=datetime.now)
    
    @property
    def name(self) -> str:
        return self.metadata.name
    
    def matches(self, text: str) -> bool:
        for trigger in self.triggers:
            if trigger.matches(text):
                return True
        return False
    
    def to_prompt_section(self) -> str:
        lines = [
            f"## Skill: {self.metadata.name}",
            f"描述: {self.metadata.description}",
        ]
        
        if self.triggers:
            trigger_desc = ", ".join([
                f"{t.type.value}:{t.pattern}" for t in self.triggers
            ])
            lines.append(f"触发: {trigger_desc}")
        
        if self.instructions:
            lines.append(f"\n{self.instructions}")
        
        return "\n".join(lines)


@dataclass
class SkillExecutionContext:
    skill: Skill
    user_message: str
    chat_id: str
    user_id: str
    platform: str
    variables: dict = field(default_factory=dict)
    conversation_history: list = field(default_factory=list)
    available_tools: list[str] = field(default_factory=list)


@dataclass
class SkillResult:
    success: bool
    response: str
    should_continue: bool = True
    used_tools: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    error: Optional[str] = None


__all__ = [
    "SkillTriggerType",
    "SkillPriority",
    "SkillTrigger",
    "SkillMetadata",
    "Skill",
    "SkillExecutionContext",
    "SkillResult",
]
