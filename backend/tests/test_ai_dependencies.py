from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException, Request

from voxly.ai.dependencies import get_ai_provider


def make_request(provider=None) -> Request:
    app = MagicMock()
    app.state.ai_provider = provider

    request = MagicMock(spec=Request)
    request.app = app

    return request


def test_get_ai_provider_returns_configured_provider() -> None:
    provider = MagicMock()

    result = get_ai_provider(make_request(provider))

    assert result is provider


def test_get_ai_provider_raises_503_when_unconfigured() -> None:
    with pytest.raises(HTTPException) as exc_info:
        get_ai_provider(make_request())

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI provider is not configured."
