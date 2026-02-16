import re
import yaml
from pathlib import Path
from typing import Optional

from .types import (
    Skill, 
    SkillMetadata, 
    SkillTrigger, 
    SkillTriggerType,
    SkillPriority
)


class SkillParser:
    FRONTMATTER_PATTERN = re.compile(
        r'^---\s*\n(.*?)\n---\s*\n(.*)$',
        re.DOTALL
    )
    
    def parse_file(self, file_path: Path) -> Optional[Skill]:
        if not file_path.exists():
            return None
        
        content = file_path.read_text(encoding="utf-8")
        return self.parse_content(content, file_path)
    
    def parse_content(self, content: str, source_path: Optional[Path] = None) -> Optional[Skill]:
        match = self.FRONTMATTER_PATTERN.match(content)
        
        if not match:
            return self._parse_simple_format(content, source_path)
        
        frontmatter_str = match.group(1)
        instructions = match.group(2).strip()
        
        try:
            frontmatter = yaml.safe_load(frontmatter_str)
        except yaml.YAMLError:
            return None
        
        metadata = self._parse_metadata(frontmatter)
        triggers = self._parse_triggers(frontmatter.get("triggers", []))
        tools = frontmatter.get("tools", [])
        examples = self._extract_examples(instructions)
        
        return Skill(
            metadata=metadata,
            triggers=triggers,
            instructions=instructions,
            examples=examples,
            tools=tools,
            source_path=source_path
        )
    
    def _parse_metadata(self, data: dict) -> SkillMetadata:
        priority_map = {
            "low": SkillPriority.LOW,
            "normal": SkillPriority.NORMAL,
            "high": SkillPriority.HIGH,
            "critical": SkillPriority.CRITICAL
        }
        
        return SkillMetadata(
            name=data.get("name", "unnamed"),
            version=data.get("version", "1.0.0"),
            description=data.get("description", ""),
            author=data.get("author", ""),
            tags=data.get("tags", []),
            priority=priority_map.get(
                data.get("priority", "normal").lower(),
                SkillPriority.NORMAL
            ),
            enabled=data.get("enabled", True),
            requires_tools=data.get("requires_tools", []),
            requires_confirmation=data.get("requires_confirmation", False),
            max_execution_time=data.get("max_execution_time", 60)
        )
    
    def _parse_triggers(self, triggers_data: list) -> list[SkillTrigger]:
        triggers = []
        
        for t in triggers_data:
            trigger_type_map = {
                "command": SkillTriggerType.COMMAND,
                "keyword": SkillTriggerType.KEYWORD,
                "intent": SkillTriggerType.INTENT,
                "manual": SkillTriggerType.MANUAL
            }
            
            trigger_type = trigger_type_map.get(
                t.get("type", "keyword").lower(),
                SkillTriggerType.KEYWORD
            )
            
            triggers.append(SkillTrigger(
                type=trigger_type,
                pattern=t.get("pattern", ""),
                case_sensitive=t.get("case_sensitive", False)
            ))
        
        return triggers
    
    def _extract_examples(self, instructions: str) -> list[str]:
        examples = []
        in_example = False
        current_example = []
        
        for line in instructions.split("\n"):
            if "```" in line:
                if in_example:
                    if current_example:
                        examples.append("\n".join(current_example))
                    current_example = []
                in_example = not in_example
            elif in_example:
                current_example.append(line)
        
        return examples
    
    def _parse_simple_format(self, content: str, source_path: Optional[Path]) -> Skill:
        lines = content.strip().split("\n")
        
        name = "unnamed"
        description = ""
        
        if lines:
            first_line = lines[0]
            if first_line.startswith("# "):
                name = first_line[2:].strip()
            elif first_line.startswith("## "):
                name = first_line[3:].strip()
        
        if len(lines) > 1:
            for line in lines[1:]:
                if line.strip() and not line.startswith("#"):
                    description = line.strip()
                    break
        
        return Skill(
            metadata=SkillMetadata(
                name=name,
                description=description
            ),
            instructions=content,
            source_path=source_path
        )


__all__ = ["SkillParser"]
