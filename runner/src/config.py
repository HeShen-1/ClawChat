import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

def load_config() -> dict:
    return {
        "llm": {
            "provider": os.getenv("LLM_PROVIDER", "openai"),
            "model": os.getenv("LLM_MODEL", "gpt-4"),
            "api_key": os.getenv("OPENAI_API_KEY", os.getenv("ANTHROPIC_API_KEY", "")),
        },
        "runner": {
            "host": "127.0.0.1",
            "port": 18790,
        },
        "security": {
            "bash": {
                "allowed": ["git", "npm", "node", "python", "pip"],
                "forbidden": ["rm -rf /", "sudo", "curl.*|sh"],
                "timeout": 30000,
            },
            "file": {
                "workspace": str(Path.home() / ".clawchat" / "workspace"),
            },
        },
        "memory": {
            "data_dir": str(Path.home() / ".clawchat"),
        },
    }
