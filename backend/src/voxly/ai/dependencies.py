from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from voxly.ai.providers.base import AIProvider


def get_ai_provider(request: Request) -> AIProvider:
    provider = getattr(request.app.state, "ai_provider", None)

    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider is not configured.",
        )

    return provider


AIProviderDependency = Annotated[
    AIProvider,
    Depends(get_ai_provider),
]
