import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from voxly.ai.providers.base import (
    AIProviderError,
    ChatMessage,
    CompletionRequest,
    ToolCall,
    ToolDefinition,
)
from voxly.ai.providers.groq import GroqProvider


@pytest.mark.asyncio
async def test_complete_returns_text_response() -> None:
    groq_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="Hello! How can I help you?",
                    tool_calls=None,
                ),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=20,
            completion_tokens=10,
        ),
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=groq_response))
        )
    )

    provider = GroqProvider(
        api_key="test-key",
        model="test-model",
        client=client,
    )

    request = CompletionRequest(
        messages=[
            ChatMessage(
                role="system",
                content="You are a helpful clinic receptionist.",
            ),
            ChatMessage(
                role="user",
                content="Hello!",
            ),
        ],
    )

    response = await provider.complete(request)

    assert response.content == "Hello! How can I help you?"
    assert response.tool_calls == []
    assert response.finish_reason == "stop"
    assert response.usage is not None
    assert response.usage.input_tokens == 20
    assert response.usage.output_tokens == 10

    client.chat.completions.create.assert_awaited_once_with(
        model="test-model",
        messages=[
            {
                "role": "system",
                "content": "You are a helpful clinic receptionist.",
            },
            {
                "role": "user",
                "content": "Hello!",
            },
        ],
        tools=None,
        temperature=0.2,
        max_completion_tokens=1024,
        stream=False,
    )


@pytest.mark.asyncio
async def test_complete_extracts_tool_calls() -> None:
    arguments = {
        "clinic_id": "clinic-123",
        "doctor_id": "doctor-456",
        "start_at": "2026-12-15T10:00:00+05:30",
    }

    groq_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call-123",
                            function=SimpleNamespace(
                                name="check_appointment_availability",
                                arguments=json.dumps(arguments),
                            ),
                        )
                    ],
                ),
                finish_reason="tool_calls",
            )
        ],
        usage=None,
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=groq_response))
        )
    )

    provider = GroqProvider(
        api_key="test-key",
        model="test-model",
        client=client,
    )

    request = CompletionRequest(
        messages=[
            ChatMessage(
                role="user",
                content="Check availability for December 15.",
            )
        ],
        tools=[
            ToolDefinition(
                name="check_appointment_availability",
                description="Check whether a doctor is available.",
                parameters={
                    "type": "object",
                    "properties": {
                        "clinic_id": {"type": "string"},
                        "doctor_id": {"type": "string"},
                        "start_at": {"type": "string"},
                    },
                    "required": ["clinic_id", "doctor_id", "start_at"],
                },
            )
        ],
    )

    response = await provider.complete(request)

    assert response.content is None
    assert len(response.tool_calls) == 1

    tool_call = response.tool_calls[0]

    assert tool_call.id == "call-123"
    assert tool_call.name == "check_appointment_availability"
    assert tool_call.arguments == arguments
    assert response.finish_reason == "tool_calls"

    actual_request = client.chat.completions.create.await_args.kwargs

    assert actual_request["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "check_appointment_availability",
                "description": "Check whether a doctor is available.",
                "parameters": request.tools[0].parameters,
            },
        }
    ]


@pytest.mark.asyncio
async def test_complete_converts_assistant_tool_calls_and_results() -> None:
    groq_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="The appointment is available.",
                    tool_calls=None,
                ),
                finish_reason="stop",
            )
        ],
        usage=None,
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=groq_response))
        )
    )

    provider = GroqProvider(
        api_key="test-key",
        model="test-model",
        client=client,
    )

    request = CompletionRequest(
        messages=[
            ChatMessage(
                role="user",
                content="Find an available appointment.",
            ),
            ChatMessage(
                role="assistant",
                content=None,
                tool_calls=[
                    ToolCall(
                        id="call-123",
                        name="check_availability",
                        arguments={"doctor_id": "doctor-456"},
                    )
                ],
            ),
            ChatMessage(
                role="tool",
                tool_call_id="call-123",
                name="check_availability",
                content='{"available": true}',
            ),
        ],
    )

    response = await provider.complete(request)

    assert response.content == "The appointment is available."

    actual_messages = client.chat.completions.create.await_args.kwargs["messages"]

    assert actual_messages == [
        {
            "role": "user",
            "content": "Find an available appointment.",
        },
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "call-123",
                    "type": "function",
                    "function": {
                        "name": "check_availability",
                        "arguments": '{"doctor_id": "doctor-456"}',
                    },
                }
            ],
        },
        {
            "role": "tool",
            "content": '{"available": true}',
            "tool_call_id": "call-123",
            "name": "check_availability",
        },
    ]


@pytest.mark.asyncio
async def test_complete_rejects_malformed_tool_arguments() -> None:
    groq_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call-123",
                            function=SimpleNamespace(
                                name="check_availability",
                                arguments='{"doctor_id": ',
                            ),
                        )
                    ],
                ),
                finish_reason="tool_calls",
            )
        ],
        usage=None,
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=groq_response))
        )
    )

    provider = GroqProvider(
        api_key="test-key",
        model="test-model",
        client=client,
    )

    request = CompletionRequest(
        messages=[ChatMessage(role="user", content="Check availability.")],
    )

    with pytest.raises(
        AIProviderError,
        match="malformed tool-call arguments",
    ):
        await provider.complete(request)


@pytest.mark.asyncio
async def test_complete_rejects_non_object_tool_arguments() -> None:
    groq_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call-123",
                            function=SimpleNamespace(
                                name="check_availability",
                                arguments='["doctor-123"]',
                            ),
                        )
                    ],
                ),
                finish_reason="tool_calls",
            )
        ],
        usage=None,
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=groq_response))
        )
    )

    provider = GroqProvider(
        api_key="test-key",
        model="test-model",
        client=client,
    )

    request = CompletionRequest(
        messages=[ChatMessage(role="user", content="Check availability.")],
    )

    with pytest.raises(
        AIProviderError,
        match="must be a JSON object",
    ):
        await provider.complete(request)


@pytest.mark.asyncio
async def test_complete_rejects_empty_choices() -> None:
    groq_response = SimpleNamespace(
        choices=[],
        usage=None,
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=groq_response))
        )
    )

    provider = GroqProvider(
        api_key="test-key",
        model="test-model",
        client=client,
    )

    request = CompletionRequest(
        messages=[ChatMessage(role="user", content="Hello!")],
    )

    with pytest.raises(
        AIProviderError,
        match="no completion choices",
    ):
        await provider.complete(request)
