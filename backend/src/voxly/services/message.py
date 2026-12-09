from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.conversation import Conversation
from voxly.models.enums import ConversationStatus, MessageRole
from voxly.models.message import Message


class MessageConversationNotFoundError(Exception):
    """Raised when a conversation does not belong to the requested clinic."""


class MessageConversationClosedError(Exception):
    """Raised when a message is added to a closed conversation."""


async def create_message(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
    role: MessageRole,
    content: str,
) -> Message:
    conversation_statement = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.clinic_id == clinic_id,
    )

    result = await session.execute(conversation_statement)
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise MessageConversationNotFoundError(
            "Conversation was not found in the requested clinic"
        )

    if conversation.status == ConversationStatus.CLOSED.value:
        raise MessageConversationClosedError(
            "Cannot add messages to a closed conversation"
        )

    message = Message(
        conversation_id=conversation_id,
        role=role.value,
        content=content,
    )

    session.add(message)
    conversation.updated_at = func.now()

    await session.flush()
    await session.refresh(conversation)
    await session.refresh(message)

    return message


async def list_messages(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
) -> list[Message]:
    conversation_statement = select(Conversation.id).where(
        Conversation.id == conversation_id,
        Conversation.clinic_id == clinic_id,
    )

    conversation = await session.scalar(conversation_statement)

    if conversation is None:
        raise MessageConversationNotFoundError(
            "Conversation was not found in the requested clinic"
        )

    message_statement = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at, Message.id)
    )

    result = await session.execute(message_statement)

    return list(result.scalars().all())
