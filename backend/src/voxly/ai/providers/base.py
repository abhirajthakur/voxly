from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# Provider exceptions
class AIProviderError(Exception):
    """Base exception for AI provider failures."""


class AIAuthenticationError(AIProviderError):
    """The provider rejected the configured credentials."""


class AIProviderAccessError(AIProviderError):
    """The credentials do not have access to the requested model or service."""


class AIRateLimitError(AIProviderError):
    """The provider rejected the request because of rate or quota limits."""


class AIInvalidRequestError(AIProviderError):
    """The provider rejected the request because it was invalid."""


class AIProviderUnavailableError(AIProviderError):
    """The provider is temporarily unavailable or returned a server error."""


class AIConnectionError(AIProviderError):
    """A network or timeout error prevented communication with the provider."""


# Shared AI data models
class ToolCall(BaseModel):
    """A tool invocation requested by the language model."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    arguments: dict[str, Any]


class ChatMessage(BaseModel):
    """Provider-independent representation of a conversation message."""

    model_config = ConfigDict(frozen=True)

    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None
    name: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


class ToolDefinition(BaseModel):
    """A function the language model is allowed to request."""

    model_config = ConfigDict(frozen=True)

    name: str
    description: str
    parameters: dict[str, Any]


class TokenUsage(BaseModel):
    """Token consumption reported by an AI provider."""

    model_config = ConfigDict(frozen=True)

    input_tokens: int | None = None
    output_tokens: int | None = None


class CompletionRequest(BaseModel):
    """Input to an AI provider."""

    model_config = ConfigDict(frozen=True)

    messages: list[ChatMessage]
    tools: list[ToolDefinition] = Field(default_factory=list)
    temperature: float = 0.2
    max_output_tokens: int = 1024
    provider_context: list[dict[str, Any]] | None = None


class CompletionResponse(BaseModel):
    """Normalized response returned by an AI provider."""

    model_config = ConfigDict(frozen=True)

    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    finish_reason: str | None = None
    usage: TokenUsage | None = None
    provider_context: list[dict[str, Any]] | None = None


# Provider interface
class AIProvider(ABC):
    """Common interface implemented by all AI providers."""

    @abstractmethod
    async def complete(
        self,
        request: CompletionRequest,
    ) -> CompletionResponse:
        """Generate a response from the supplied conversation."""
        raise NotImplementedError

    async def close(self) -> None:
        """Release provider resources."""
        return None
