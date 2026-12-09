from typing import cast
from unittest.mock import MagicMock

import pytest

from voxly.ai.providers.factory import (
    ProviderName,
    create_ai_provider,
)
from voxly.core.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        gemini_api_key="gemini-test-key",
        gemini_model="test-gemini-model",
        groq_api_key="groq-test-key",
        groq_model="test-groq-model",
    )


def test_factory_creates_gemini_provider(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_instance = MagicMock()

    provider_class = MagicMock(return_value=provider_instance)
    monkeypatch.setattr(
        "voxly.ai.providers.factory.GeminiProvider",
        provider_class,
    )

    provider = create_ai_provider("gemini", settings)

    assert provider is provider_instance
    provider_class.assert_called_once_with(
        api_key="gemini-test-key",
        model="test-gemini-model",
    )


def test_factory_creates_groq_provider(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_instance = MagicMock()

    provider_class = MagicMock(return_value=provider_instance)
    monkeypatch.setattr(
        "voxly.ai.providers.factory.GroqProvider",
        provider_class,
    )

    provider = create_ai_provider("groq", settings)

    assert provider is provider_instance
    provider_class.assert_called_once_with(
        api_key="groq-test-key",
        model="test-groq-model",
    )


def test_factory_rejects_missing_gemini_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        gemini_api_key=None,
    )

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        create_ai_provider("gemini", settings)


def test_factory_rejects_missing_groq_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        groq_api_key=None,
    )

    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        create_ai_provider("groq", settings)


def test_factory_rejects_unsupported_provider(
    settings: Settings,
) -> None:
    unsupported_provider = cast(ProviderName, "openai")

    with pytest.raises(ValueError, match="Unsupported AI provider"):
        create_ai_provider(unsupported_provider, settings)
