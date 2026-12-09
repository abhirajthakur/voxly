from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from voxly.api.dependencies import DatabaseSession
from voxly.schemas.conversation import (
    ConversationAssign,
    ConversationCreate,
    ConversationRead,
)
from voxly.services.conversation import (
    ConversationNotFoundError,
    ConversationStateError,
    get_conversation_by_id,
    list_conversations,
    request_human_handoff,
    resume_ai_handling,
)
from voxly.services.conversation import (
    assign_conversation_to_human as assign_conversation_to_human_service,
)
from voxly.services.conversation import (
    close_conversation as close_conversation_service,
)
from voxly.services.conversation import (
    create_conversation as create_conversation_service,
)

conversations_router = APIRouter(
    prefix="/clinics/{clinic_id}/conversations",
    tags=["Conversations"],
)


@conversations_router.post(
    "",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    clinic_id: UUID,
    conversation_data: ConversationCreate,
    session: DatabaseSession,
) -> ConversationRead:
    try:
        conversation = await create_conversation_service(
            session,
            clinic_id,
            conversation_data.channel,
            conversation_data.patient_id,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    return ConversationRead.model_validate(conversation)


@conversations_router.get(
    "",
    response_model=list[ConversationRead],
)
async def get_conversations(
    clinic_id: UUID,
    session: DatabaseSession,
) -> list[ConversationRead]:
    conversations = await list_conversations(session, clinic_id)

    return [
        ConversationRead.model_validate(conversation) for conversation in conversations
    ]


@conversations_router.get(
    "/{conversation_id}",
    response_model=ConversationRead,
)
async def get_conversation(
    clinic_id: UUID,
    conversation_id: UUID,
    session: DatabaseSession,
) -> ConversationRead:
    conversation = await get_conversation_by_id(
        session,
        clinic_id,
        conversation_id,
    )

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    return ConversationRead.model_validate(conversation)


@conversations_router.post(
    "/{conversation_id}/handoff",
    response_model=ConversationRead,
)
async def handoff_conversation(
    clinic_id: UUID,
    conversation_id: UUID,
    session: DatabaseSession,
) -> ConversationRead:
    try:
        conversation = await request_human_handoff(
            session,
            clinic_id,
            conversation_id,
        )
    except ConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ConversationStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return ConversationRead.model_validate(conversation)


@conversations_router.post(
    "/{conversation_id}/assign",
    response_model=ConversationRead,
)
async def assign_conversation_to_human(
    clinic_id: UUID,
    conversation_id: UUID,
    assignment: ConversationAssign,
    session: DatabaseSession,
) -> ConversationRead:
    try:
        conversation = await assign_conversation_to_human_service(
            session,
            clinic_id,
            conversation_id,
            assignment.assigned_to,
        )
    except ConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ConversationStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return ConversationRead.model_validate(conversation)


@conversations_router.post(
    "/{conversation_id}/resume",
    response_model=ConversationRead,
)
async def resume_conversation(
    clinic_id: UUID,
    conversation_id: UUID,
    session: DatabaseSession,
) -> ConversationRead:
    try:
        conversation = await resume_ai_handling(
            session,
            clinic_id,
            conversation_id,
        )
    except ConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ConversationStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return ConversationRead.model_validate(conversation)


@conversations_router.post(
    "/{conversation_id}/close",
    response_model=ConversationRead,
)
async def close_conversation(
    clinic_id: UUID,
    conversation_id: UUID,
    session: DatabaseSession,
) -> ConversationRead:
    try:
        conversation = await close_conversation_service(
            session,
            clinic_id,
            conversation_id,
        )
    except ConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    return ConversationRead.model_validate(conversation)
