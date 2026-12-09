from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai import interactions

from voxly.ai.providers.base import (
    ChatMessage,
    CompletionRequest,
    ToolDefinition,
)
from voxly.ai.providers.gemini import GeminiProvider


@pytest.fixture
def mock_client():
    client = MagicMock()
    client.interactions.create = AsyncMock()
    return client


@pytest.fixture
def provider(mock_client):
    return GeminiProvider(
        api_key="test-key",
        model="gemini-3.8-flash",
        client=mock_client,
    )


@pytest.mark.asyncio
async def test_complete_returns_text_response(provider, mock_client):
    model_step = SimpleNamespace(
        type="model_output",
        model_dump=lambda mode: {
            "type": "model_output",
            "content": [{"type": "text", "text": "Hello!"}],
        },
    )

    mock_client.interactions.create.return_value = (
        interactions.Interaction.model_construct(
            output_text="Hello!",
            steps=[model_step],
            status="completed",
            usage=None,
        )
    )

    response = await provider.complete(
        CompletionRequest(
            messages=[
                ChatMessage(role="user", content="Hi"),
            ],
        )
    )

    assert response.content == "Hello!"
    assert response.tool_calls == []
    assert response.provider_context is not None
    assert response.provider_context[0]["type"] == "user_input"
    assert response.provider_context[1]["type"] == "model_output"

    mock_client.interactions.create.assert_awaited_once()
    kwargs = mock_client.interactions.create.await_args.kwargs
    assert kwargs["store"] is False
    assert kwargs["model"] == "gemini-3.8-flash"


@pytest.mark.asyncio
async def test_complete_returns_function_calls(provider, mock_client):
    function_step = SimpleNamespace(
        type="function_call",
        id="call-123",
        name="check_availability",
        arguments={"doctor_id": "doctor-123"},
        model_dump=lambda mode: {
            "type": "function_call",
            "id": "call-123",
            "name": "check_availability",
            "arguments": {"doctor_id": "doctor-123"},
        },
    )

    mock_client.interactions.create.return_value = (
        interactions.Interaction.model_construct(
            output_text=None,
            steps=[function_step],
            status="requires_action",
            usage=None,
        )
    )

    response = await provider.complete(
        CompletionRequest(
            messages=[
                ChatMessage(
                    role="user",
                    content="Is the doctor available?",
                ),
            ],
            tools=[
                ToolDefinition(
                    name="check_availability",
                    description="Check a doctor's availability.",
                    parameters={
                        "type": "object",
                        "properties": {
                            "doctor_id": {"type": "string"},
                        },
                        "required": ["doctor_id"],
                    },
                ),
            ],
        )
    )

    assert len(response.tool_calls) == 1
    assert response.tool_calls[0].id == "call-123"
    assert response.tool_calls[0].name == "check_availability"
    assert response.tool_calls[0].arguments == {
        "doctor_id": "doctor-123",
    }
    assert response.provider_context[-1]["type"] == "function_call"

    kwargs = mock_client.interactions.create.await_args.kwargs
    assert kwargs["tools"][0]["name"] == "check_availability"


def test_tool_message_converts_to_function_result():
    message = ChatMessage(
        role="tool",
        tool_call_id="call-123",
        name="check_availability",
        content='{"available": true}',
    )

    step = GeminiProvider._message_to_step(message)

    assert step == {
        "type": "function_result",
        "call_id": "call-123",
        "name": "check_availability",
        "result": [
            {
                "type": "text",
                "text": '{"available": true}',
            }
        ],
    }


def test_tool_message_requires_call_id():
    message = ChatMessage(
        role="tool",
        name="check_availability",
        content="Available",
    )

    with pytest.raises(ValueError, match="tool_call_id"):
        GeminiProvider._message_to_step(message)


@pytest.mark.asyncio
async def test_tool_call_round_trip_preserves_gemini_history(
    provider,
    mock_client,
):
    function_step = SimpleNamespace(
        type="function_call",
        id="call-123",
        name="check_availability",
        arguments={"doctor_id": "doctor-123"},
        model_dump=lambda mode: {
            "type": "function_call",
            "id": "call-123",
            "name": "check_availability",
            "arguments": {"doctor_id": "doctor-123"},
        },
    )

    mock_client.interactions.create.return_value = (
        interactions.Interaction.model_construct(
            output_text=None,
            steps=[function_step],
            status="requires_action",
            usage=None,
        )
    )

    # First turn: Gemini requests a tool call.
    first_response = await provider.complete(
        CompletionRequest(
            messages=[
                ChatMessage(
                    role="user",
                    content="Is the doctor available?",
                ),
            ],
        )
    )

    assert len(first_response.tool_calls) == 1

    # Simulate our backend executing the tool.
    tool_result = '{"available": true}'

    model_output_step = SimpleNamespace(
        type="model_output",
        model_dump=lambda mode: {
            "type": "model_output",
            "content": [{"type": "text", "text": "The doctor is available."}],
        },
    )

    mock_client.interactions.create.return_value = (
        interactions.Interaction.model_construct(
            output_text="The doctor is available.",
            steps=[model_output_step],
            status="completed",
            usage=None,
        )
    )

    # Second turn: send the tool result and preserved history.
    second_response = await provider.complete(
        CompletionRequest(
            messages=[
                ChatMessage(
                    role="user",
                    content="Is the doctor available?",
                ),
                ChatMessage(
                    role="tool",
                    tool_call_id="call-123",
                    name="check_availability",
                    content=tool_result,
                ),
            ],
            provider_context=first_response.provider_context,
        )
    )

    assert second_response.content == "The doctor is available."

    second_call = mock_client.interactions.create.await_args.kwargs
    history = second_call["input"]

    assert len(history) == 3
    assert history[0]["type"] == "user_input"
    assert history[1]["type"] == "function_call"
    assert history[2] == {
        "type": "function_result",
        "call_id": "call-123",
        "name": "check_availability",
        "result": [{"type": "text", "text": tool_result}],
    }

    assert second_call["store"] is False
