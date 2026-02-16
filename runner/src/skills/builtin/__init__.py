from pathlib import Path


BUILTIN_SKILLS_DIR = Path(__file__).parent


def get_builtin_skill_paths() -> list[Path]:
    return [
        BUILTIN_SKILLS_DIR / "translator.md",
    ]


__all__ = ["BUILTIN_SKILLS_DIR", "get_builtin_skill_paths"]
