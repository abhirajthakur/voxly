from typing import Literal

from voxly.ai.providers.base import AIProvider
from voxly.ai.providers.gemini import GeminiProvider
from voxly.ai.providers.groq import GroqProvider
from voxly.core.config import Settings, get_settings

ProviderName = Literal["gemini", "groq"]


def create_ai_provider(
    provider_name: ProviderName,
    settings: Settings,
) -> AIProvider:
    if provider_name == "gemini":
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is not configured.")

        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )

    if provider_name == "groq":
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY is not configured.")

        return GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
        )

    raise ValueError(f"Unsupported AI provider: {provider_name}")


def get_ai_provider() -> AIProvider:
    settings = get_settings()
    return create_ai_provider(settings.ai_provider, settings)
