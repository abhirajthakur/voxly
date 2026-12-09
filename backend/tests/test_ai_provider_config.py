import pytest
from pydantic import ValidationError

from voxly.core.config import Settings


def test_settings_default_to_gemini() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
    )

    assert settings.ai_provider == "gemini"


@pytest.mark.parametrize("provider", ["gemini", "groq"])
def test_settings_accept_supported_providers(provider: str) -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        ai_provider=provider,  # pyright: ignore[reportArgumentType]
    )

    assert settings.ai_provider == provider


def test_settings_reject_unsupported_provider() -> None:
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+asyncpg://test:test@localhost/test",
            ai_provider="openai",   # pyright: ignore[reportArgumentType]
        )
