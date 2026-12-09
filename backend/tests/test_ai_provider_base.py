import pytest

from voxly.ai.providers.base import (
    ChatMessage,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
    ToolCall,
    ToolDefinition,
)


def test_create_chat_message() -> None:
    message = ChatMessage(
        role="user",
        content="I need an appointment.",
    )

    assert message.role == "user"
    assert message.content == "I need an appointment."


def test_create_completion_request() -> None:
    request = CompletionRequest(
        messages=[
            ChatMessage(role="user", content="Hello"),
        ],
    )

    assert len(request.messages) == 1
    assert request.temperature == 0.2
    assert request.max_output_tokens == 1024
    assert request.tools == []


def test_create_tool_definition() -> None:
    tool = ToolDefinition(
        name="check_availability",
        description="Check available appointment slots.",
        parameters={
            "type": "object",
            "properties": {
                "doctor_id": {"type": "string"},
            },
            "required": ["doctor_id"],
        },
    )

    assert tool.name == "check_availability"
    assert "doctor_id" in tool.parameters["properties"]


def test_create_completion_response_with_tool_call() -> None:
    response = CompletionResponse(
        tool_calls=[
            ToolCall(
                id="call_123",
                name="check_availability",
                arguments={"doctor_id": "doctor_123"},
            ),
        ],
        finish_reason="tool_calls",
    )

    assert len(response.tool_calls) == 1
    assert response.tool_calls[0].name == "check_availability"


def test_create_completion_response_with_text() -> None:
    response = CompletionResponse(
        content="Hello! How can I help you?",
        usage=TokenUsage(
            input_tokens=20,
            output_tokens=10,
        ),
    )

    assert response.content == "Hello! How can I help you?"
    assert response.usage is not None
    assert response.usage.input_tokens == 20


def test_chat_message_rejects_invalid_role() -> None:
    with pytest.raises(ValueError):
        ChatMessage(role="invalid", content="Hello")  # type: ignore[arg-type]


def test_chat_message_supports_assistant_tool_calls():
    message = ChatMessage(
        role="assistant",
        tool_calls=[
            ToolCall(
                id="call_123",
                name="check_availability",
                arguments={"date": "2026-12-11"},
            )
        ],
    )

    assert len(message.tool_calls) == 1
    assert message.tool_calls[0].name == "check_availability"
    assert message.tool_calls[0].arguments == {"date": "2026-12-11"}


def test_completion_response_preserves_provider_context():
    history = [
        {
            "type": "user_input",
            "content": [{"type": "text", "text": "Hello"}],
        },
        {
            "type": "model_output",
            "content": [{"type": "text", "text": "Hi there!"}],
        },
    ]

    response = CompletionResponse(
        content="Hi there!",
        provider_context=history,
    )

    assert response.provider_context == history
