from typing import Type
from .base import BaseProvider
from .openai import OpenAIProvider
from .anthropic import AnthropicProvider
from .deepseek import DeepSeekProvider
from .zhipu import ZhipuProvider
from .kimi import KimiProvider
from .qwen import QwenProvider
from .google import GoogleProvider
from .openrouter import OpenRouterProvider


PROVIDERS: dict[str, Type[BaseProvider]] = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "deepseek": DeepSeekProvider,
    "zhipu": ZhipuProvider,
    "kimi": KimiProvider,
    "qwen": QwenProvider,
    "google": GoogleProvider,
    "openrouter": OpenRouterProvider,
}


def create_provider(
    provider: str,
    model: str,
    api_key: str,
    **kwargs
) -> BaseProvider:
    provider_class = PROVIDERS.get(provider)
    if not provider_class:
        raise ValueError(f"Unknown provider: {provider}. Available: {list(PROVIDERS.keys())}")
    
    return provider_class(model=model, api_key=api_key, **kwargs)


def get_available_providers() -> list[str]:
    return list(PROVIDERS.keys())


__all__ = [
    "BaseProvider",
    "create_provider",
    "get_available_providers",
    "PROVIDERS",
]
