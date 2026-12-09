import json
from typing import Any, cast

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
)
from groq.types.chat import (
    ChatCompletionMessageParam,
    ChatCompletionToolParam,
)

from voxly.ai.providers.base import (
    AIAuthenticationError,
    AIInvalidRequestError,
    AIProvider,
    AIProviderAccessError,
    AIProviderError,
    AIProviderUnavailableError,
    AIRateLimitError,
    ChatMessage,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
    ToolCall,
)
from voxly.ai.providers.base import (
    AIConnectionError as VoxlyConnectionError,
)


def _translate_groq_error(exc: Exception) -> None:
    """Translate recognized Groq SDK failures into Voxly errors."""
    status_code = exc.status_code if isinstance(exc, APIStatusError) else None

    if status_code == 401:
        raise AIAuthenticationError("Groq authentication failed.") from exc

    if status_code == 403:
        raise AIProviderAccessError("Groq access was denied.") from exc

    if status_code == 429:
        raise AIRateLimitError("Groq rate limit reached.") from exc

    if isinstance(status_code, int):
        if 400 <= status_code < 500:
            raise AIInvalidRequestError("Groq rejected the request.") from exc

        if 500 <= status_code < 600:
            raise AIProviderUnavailableError(
                "Groq is temporarily unavailable."
            ) from exc

    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        raise VoxlyConnectionError("Could not connect to Groq.") from exc


class GroqProvider(AIProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("A Groq API key is required.")

        self.model = model
        self._client = client or AsyncGroq(api_key=api_key)

    async def complete(
        self,
        request: CompletionRequest,
    ) -> CompletionResponse:
        if not request.messages:
            raise ValueError("At least one message is required.")

        messages: list[ChatCompletionMessageParam] = [
            cast(
                ChatCompletionMessageParam,
                self._message_to_dict(message),
            )
            for message in request.messages
        ]

        tools: list[ChatCompletionToolParam] = [
            cast(
                ChatCompletionToolParam,
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters,
                    },
                },
            )
            for tool in request.tools
        ]

        try:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools or None,
                temperature=request.temperature,
                max_completion_tokens=request.max_output_tokens,
                stream=False,
            )
        except Exception as exc:
            _translate_groq_error(exc)
            raise

        if not response.choices:
            raise AIProviderError("Groq returned no completion choices.")

        choice = response.choices[0]
        assistant_message = choice.message

        tool_calls = []

        for call in assistant_message.tool_calls or []:
            try:
                arguments = json.loads(call.function.arguments)
            except (json.JSONDecodeError, TypeError) as exc:
                raise AIProviderError(
                    "Groq returned malformed tool-call arguments."
                ) from exc

            if not isinstance(arguments, dict):
                raise AIProviderError("Groq tool-call arguments must be a JSON object.")

            tool_calls.append(
                ToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=arguments,
                )
            )

        usage = response.usage

        return CompletionResponse(
            content=assistant_message.content,
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason,
            usage=(
                TokenUsage(
                    input_tokens=usage.prompt_tokens,
                    output_tokens=usage.completion_tokens,
                )
                if usage
                else None
            ),
        )

    @staticmethod
    def _message_to_dict(message: ChatMessage) -> dict[str, Any]:
        result: dict[str, Any] = {
            "role": message.role,
        }

        if message.content is not None:
            result["content"] = message.content

        if message.name is not None:
            result["name"] = message.name

        if message.tool_call_id is not None:
            result["tool_call_id"] = message.tool_call_id

        if message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": json.dumps(call.arguments),
                    },
                }
                for call in message.tool_calls
            ]

        return result

    async def close(self) -> None:
        await self._client.close()
