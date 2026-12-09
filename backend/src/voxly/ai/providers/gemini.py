from typing import Any, TypeGuard

from google import genai
from google.genai import errors, interactions

from voxly.ai.providers.base import (
    AIAuthenticationError,
    AIConnectionError,
    AIInvalidRequestError,
    AIProvider,
    AIProviderAccessError,
    AIProviderUnavailableError,
    AIRateLimitError,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
    ToolCall,
)


def is_interaction(
    response: object,
) -> TypeGuard[interactions.Interaction]:
    """Narrow the SDK's union response type to a regular Interaction."""
    return isinstance(response, interactions.Interaction)


def _translate_gemini_error(exc: Exception) -> None:
    """Translate recognized Gemini SDK failures into Voxly errors."""
    status_code = getattr(exc, "status_code", None)

    # The older public Google SDK error hierarchy uses `code`.
    if isinstance(exc, errors.APIError):
        status_code = exc.code

    if isinstance(status_code, int):
        error_types = {
            401: AIAuthenticationError,
            403: AIProviderAccessError,
            429: AIRateLimitError,
        }

        error_type = error_types.get(status_code)

        if error_type is not None:
            raise error_type("Gemini request failed.") from exc

        if 400 <= status_code < 500:
            raise AIInvalidRequestError("Gemini rejected the request.") from exc

        if 500 <= status_code < 600:
            raise AIProviderUnavailableError(
                "Gemini is temporarily unavailable."
            ) from exc

    # Avoid depending on Google's private exception classes.
    exception_names = {cls.__name__ for cls in type(exc).__mro__}

    if exception_names.intersection(
        {
            "APIConnectionError",
            "APITimeoutError",
        }
    ):
        raise AIConnectionError("Could not connect to Gemini.") from exc


class GeminiProvider(AIProvider):
    """Gemini implementation using the stateless Interactions API."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("A Gemini API key is required.")

        self.model = model
        self._client = client or genai.Client(api_key=api_key).aio

    async def complete(
        self,
        request: CompletionRequest,
    ) -> CompletionResponse:
        if not request.messages:
            raise ValueError("At least one message is required.")

        system_messages = [
            message.content
            for message in request.messages
            if message.role == "system" and message.content
        ]

        # provider_context contains the Gemini-specific steps from
        # previous calls. Append only the latest message.
        latest_message = request.messages[-1]
        new_step = self._message_to_step(latest_message)

        history = list(request.provider_context or [])
        history.append(new_step)

        tools = [
            {
                "type": "function",
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            }
            for tool in request.tools
        ]

        try:
            raw_interaction = await self._client.interactions.create(
                model=self.model,
                input=list(history),
                store=False,
                stream=False,
                tools=tools or None,
                system_instruction="\n\n".join(system_messages) or None,
                generation_config={
                    "temperature": request.temperature,
                    "max_output_tokens": request.max_output_tokens,
                },
            )
        except Exception as exc:
            _translate_gemini_error(exc)
            raise

        if not is_interaction(raw_interaction):
            raise TypeError("Expected a non-streaming Gemini Interaction response.")

        interaction = raw_interaction

        response_steps = [
            step.model_dump(mode="json") for step in (interaction.steps or [])
        ]

        history.extend(response_steps)

        tool_calls = [
            ToolCall(
                id=step.id,
                name=step.name,
                arguments=step.arguments,
            )
            for step in (interaction.steps or [])
            if step.type == "function_call"
        ]

        usage = interaction.usage

        return CompletionResponse(
            content=interaction.output_text or None,
            tool_calls=tool_calls,
            finish_reason=interaction.status,
            usage=(
                TokenUsage(
                    input_tokens=getattr(
                        usage,
                        "total_input_tokens",
                        None,
                    ),
                    output_tokens=getattr(
                        usage,
                        "total_output_tokens",
                        None,
                    ),
                )
                if usage
                else None
            ),
            provider_context=history,
        )

    @staticmethod
    def _message_to_step(message: Any) -> dict[str, Any]:
        """Convert a shared message into a Gemini Interactions step."""

        if message.role == "user":
            return {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": message.content or "",
                    }
                ],
            }

        if message.role == "tool":
            if not message.tool_call_id:
                raise ValueError("Tool messages require a tool_call_id.")

            return {
                "type": "function_result",
                "call_id": message.tool_call_id,
                "name": message.name,
                "result": [
                    {
                        "type": "text",
                        "text": message.content or "",
                    }
                ],
            }

        raise ValueError(
            "Gemini expects each new turn to be a user message or tool result."
        )

    async def close(self) -> None:
        """Close the underlying SDK client."""
        await self._client.aclose()
