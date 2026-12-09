from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from voxly.ai.providers.base import AIProvider
from voxly.core.config import get_settings
from voxly.main import app


def test_lifespan_does_not_create_provider_without_api_key(
    monkeypatch,
) -> None:
    settings = get_settings().model_copy(
        update={
            "ai_provider": "gemini",
            "gemini_api_key": None,
        }
    )

    monkeypatch.setattr(
        "voxly.main.get_settings",
        lambda: settings,
    )

    with TestClient(app):
        assert app.state.ai_provider is None


def test_lifespan_creates_and_closes_provider(
    monkeypatch,
) -> None:
    settings = get_settings().model_copy(
        update={
            "ai_provider": "gemini",
            "gemini_api_key": "test-key",
        }
    )

    provider = MagicMock(spec=AIProvider)
    provider.close = AsyncMock()

    create_provider = MagicMock(return_value=provider)

    monkeypatch.setattr(
        "voxly.main.get_settings",
        lambda: settings,
    )
    monkeypatch.setattr(
        "voxly.main.create_ai_provider",
        create_provider,
    )

    with TestClient(app):
        assert app.state.ai_provider is provider

    create_provider.assert_called_once_with("gemini", settings)
    provider.close.assert_awaited_once()
