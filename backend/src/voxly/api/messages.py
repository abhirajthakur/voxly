from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from voxly.api.dependencies import DatabaseSession
from voxly.schemas.message import MessageCreate, MessageRead
from voxly.services.message import (
    MessageConversationClosedError,
    MessageConversationNotFoundError,
    create_message,
    list_messages,
)

messages_router = APIRouter(
    prefix="/clinics/{clinic_id}/conversations/{conversation_id}/messages",
    tags=["Messages"],
)


@messages_router.post(
    "",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    clinic_id: UUID,
    conversation_id: UUID,
    message_data: MessageCreate,
    session: DatabaseSession,
) -> MessageRead:
    try:
        message = await create_message(
            session,
            clinic_id,
            conversation_id,
            message_data.role,
            message_data.content,
        )
    except MessageConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except MessageConversationClosedError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return MessageRead.model_validate(message)


@messages_router.get(
    "",
    response_model=list[MessageRead],
)
async def get_messages(
    clinic_id: UUID,
    conversation_id: UUID,
    session: DatabaseSession,
) -> list[MessageRead]:
    try:
        messages = await list_messages(
            session,
            clinic_id,
            conversation_id,
        )
    except MessageConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    return [MessageRead.model_validate(message) for message in messages]
