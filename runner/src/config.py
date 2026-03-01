import os
from pathlib import Path
from dotenv import load_dotenv
import yaml

env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)

config_path = Path(__file__).parent.parent.parent / "config.yaml"

API_KEY_MAP = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "zhipu": "ZHIPU_API_KEY",
    "qwen": "QWEN_API_KEY",
    "kimi": "KIMI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "volcengine": "VOLCENGINE_API_KEY",
    "modelscope": "MODELSCOPE_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "google": "GOOGLE_API_KEY",
}

PROVIDER_ENDPOINTS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "modelscope": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
    "qwen": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
    "zhipu": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
    "kimi": "https://api.moonshot.cn/v1/chat/completions",
    "deepseek": "https://api.deepseek.com/v1/chat/completions",
    "volcengine": "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


def load_yaml_config() -> dict:
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    return {}


def load_config() -> dict:
    yaml_config = load_yaml_config()
    
    provider = os.getenv("LLM_PROVIDER", "openai")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    api_key_env = API_KEY_MAP.get(provider, "OPENAI_API_KEY")
    api_key = os.getenv(api_key_env, "")
    
    base_url = yaml_config.get("llm", {}).get("base_url", "")
    if not base_url and provider in PROVIDER_ENDPOINTS:
        base_url = PROVIDER_ENDPOINTS[provider]
    
    amap_config = yaml_config.get("services", {}).get("amap", {})
    amap_enabled_str = os.getenv("AMAP_ENABLED")
    if amap_enabled_str is not None:
        amap_enabled = amap_enabled_str.lower() == "true"
    else:
        amap_enabled = amap_config.get("enabled", False)
    amap_api_key = os.getenv("AMAP_API_KEY") or amap_config.get("apiKey", "")
    
    tavily_config = yaml_config.get("services", {}).get("tavily", {})
    tavily_enabled_str = os.getenv("TAVILY_ENABLED")
    if tavily_enabled_str is not None:
        tavily_enabled = tavily_enabled_str.lower() == "true"
    else:
        tavily_enabled = tavily_config.get("enabled", False)
    tavily_api_key = os.getenv("TAVILY_API_KEY") or tavily_config.get("api_key", "")
    
    memory_config = yaml_config.get("memory", {})
    
    skills_config = yaml_config.get("skills", {})
    
    security_config = yaml_config.get("security", {
        "bash": {
            "allowed": ["git", "npm", "node", "python", "pip"],
            "forbidden": ["rm -rf /", "sudo", "curl.*|sh"],
            "timeout": 30000,
        },
        "file": {
            "workspace": str(Path.home() / ".clawchat" / "workspace"),
        },
    })
    
    return {
        "llm": {
            "provider": provider,
            "model": model,
            "api_key": api_key,
            "base_url": base_url,
        },
        "runner": yaml_config.get("runner", {
            "host": "127.0.0.1",
            "port": 18790,
        }),
        "gateway": yaml_config.get("gateway", {
            "host": "0.0.0.0",
            "port": 18789,
            "httpPort": 18793,
        }),
        "channels": yaml_config.get("channels", {}),
        "security": security_config,
        "memory": memory_config,
        "skills": skills_config,
        "services": {
            "amap": {
                "enabled": amap_enabled,
                "api_key": amap_api_key,
            },
            "tavily": {
                "enabled": tavily_enabled,
                "api_key": tavily_api_key,
            },
        },
    }
