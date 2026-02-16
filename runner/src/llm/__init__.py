from .gateway import LLMGateway
from .types import (
    ToolDefinition,
    ToolCall,
    Message,
    LLMResponse,
    FinishReason,
)
from .providers import create_provider, get_available_providers


def create_gateway(config: dict) -> LLMGateway:
    provider = config.get("provider", "openai")
    model = config.get("model", "gpt-4o-mini")
    api_key = config.get("api_key")
    base_url = config.get("base_url")
    
    kwargs = {}
    if base_url:
        kwargs["base_url"] = base_url
    
    provider_instance = create_provider(provider, model, api_key, **kwargs)
    return LLMGateway(provider_instance)


__all__ = [
    "LLMGateway",
    "create_gateway",
    "create_provider",
    "get_available_providers",
    "ToolDefinition",
    "ToolCall",
    "Message",
    "LLMResponse",
    "FinishReason",
]
