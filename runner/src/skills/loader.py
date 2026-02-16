from pathlib import Path
from typing import Optional
from datetime import datetime
import hashlib

from .parser import SkillParser
from .types import Skill


class SkillLoader:
    SKILL_FILE_NAMES = ["SKILL.md", "skill.md", "Skill.md"]
    
    def __init__(self, parser: Optional[SkillParser] = None):
        self.parser = parser or SkillParser()
        self._cache: dict[str, tuple[Skill, str, datetime]] = {}
    
    def scan_directory(
        self, 
        directory: Path,
        recursive: bool = True
    ) -> list[Path]:
        skill_files = []
        
        if not directory.exists():
            return skill_files
        
        if recursive:
            for skill_file in directory.rglob("*"):
                if skill_file.name in self.SKILL_FILE_NAMES:
                    skill_files.append(skill_file)
        else:
            for name in self.SKILL_FILE_NAMES:
                skill_file = directory / name
                if skill_file.exists():
                    skill_files.append(skill_file)
        
        return skill_files
    
    def load_skill(self, file_path: Path) -> Optional[Skill]:
        file_path = Path(file_path)
        
        if not file_path.exists():
            return None
        
        content_hash = self._compute_hash(file_path)
        cache_key = str(file_path)
        
        if cache_key in self._cache:
            cached_skill, cached_hash, _ = self._cache[cache_key]
            if cached_hash == content_hash:
                return cached_skill
        
        skill = self.parser.parse_file(file_path)
        
        if skill:
            self._cache[cache_key] = (skill, content_hash, datetime.now())
        
        return skill
    
    def load_skills_from_paths(
        self, 
        paths: list
    ) -> list[Skill]:
        skills = []
        
        for path in paths:
            path = Path(path)
            
            if path.is_file():
                skill = self.load_skill(path)
                if skill:
                    skills.append(skill)
            elif path.is_dir():
                skill_files = self.scan_directory(path)
                for skill_file in skill_files:
                    skill = self.load_skill(skill_file)
                    if skill:
                        skills.append(skill)
        
        return skills
    
    def reload_skill(self, file_path: Path) -> Optional[Skill]:
        cache_key = str(file_path)
        if cache_key in self._cache:
            del self._cache[cache_key]
        
        return self.load_skill(file_path)
    
    def unload_skill(self, file_path: Path) -> bool:
        cache_key = str(file_path)
        if cache_key in self._cache:
            del self._cache[cache_key]
            return True
        return False
    
    def get_cached_skills(self) -> list[Skill]:
        return [skill for skill, _, _ in self._cache.values()]
    
    def get_skill_by_name(self, name: str) -> Optional[Skill]:
        for skill in self.get_cached_skills():
            if skill.name == name:
                return skill
        return None
    
    def check_for_updates(self) -> list[str]:
        updated = []
        
        for cache_key, (skill, cached_hash, _) in list(self._cache.items()):
            file_path = Path(cache_key)
            if file_path.exists():
                current_hash = self._compute_hash(file_path)
                if current_hash != cached_hash:
                    updated.append(cache_key)
        
        return updated
    
    def _compute_hash(self, file_path: Path) -> str:
        content = file_path.read_bytes()
        return hashlib.md5(content).hexdigest()


__all__ = ["SkillLoader"]
