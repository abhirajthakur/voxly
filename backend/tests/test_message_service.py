from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.enums import ConversationChannel, MessageRole
from voxly.schemas.clinic import ClinicCreate
from voxly.services.clinic import create_clinic
from voxly.services.conversation import (
    close_conversation,
    create_conversation,
)
from voxly.services.message import (
    MessageConversationClosedError,
    MessageConversationNotFoundError,
    create_message,
    list_messages,
)


@pytest.mark.asyncio
async def test_create_message(
    db_session: AsyncSession,
) -> None:
    clinic = await create_clinic(
        db_session,
        ClinicCreate(name="Test Clinic", timezone="UTC"),
    )
    conversation = await create_conversation(
        db_session,
        clinic.id,
        ConversationChannel.WHATSAPP,
    )

    message = await create_message(
        db_session,
        clinic.id,
        conversation.id,
        MessageRole.USER,
        "Hello, I need an appointment.",
    )

    assert message.conversation_id == conversation.id
    assert message.role == "user"
    assert message.content == "Hello, I need an appointment."
    assert message.created_at is not None


@pytest.mark.asyncio
async def test_list_messages_in_chronological_order(
    db_session: AsyncSession,
) -> None:
    clinic = await create_clinic(
        db_session,
        ClinicCreate(name="Test Clinic", timezone="UTC"),
    )
    conversation = await create_conversation(
        db_session,
        clinic.id,
        ConversationChannel.WHATSAPP,
    )

    first_message = await create_message(
        db_session,
        clinic.id,
        conversation.id,
        MessageRole.USER,
        "Hello",
    )
    second_message = await create_message(
        db_session,
        clinic.id,
        conversation.id,
        MessageRole.ASSISTANT,
        "How can I help?",
    )

    first_message.created_at = first_message.created_at - timedelta(seconds=2)
    second_message.created_at = first_message.created_at + timedelta(seconds=1)

    await db_session.flush()

    await db_session.refresh(first_message)
    await db_session.refresh(second_message)

    messages = await list_messages(
        db_session,
        clinic.id,
        conversation.id,
    )

    assert len(messages) == 2
    assert messages[0].id == first_message.id
    assert messages[1].id == second_message.id


@pytest.mark.asyncio
async def test_cannot_add_message_to_closed_conversation(
    db_session: AsyncSession,
) -> None:
    clinic = await create_clinic(
        db_session,
        ClinicCreate(name="Test Clinic", timezone="UTC"),
    )
    conversation = await create_conversation(
        db_session,
        clinic.id,
        ConversationChannel.WHATSAPP,
    )

    await close_conversation(
        db_session,
        clinic.id,
        conversation.id,
    )

    with pytest.raises(MessageConversationClosedError):
        await create_message(
            db_session,
            clinic.id,
            conversation.id,
            MessageRole.USER,
            "Can I still book?",
        )


@pytest.mark.asyncio
async def test_cannot_create_message_for_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_clinic(
        db_session,
        ClinicCreate(name="Clinic A", timezone="UTC"),
    )
    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="Clinic B", timezone="UTC"),
    )
    conversation = await create_conversation(
        db_session,
        clinic_b.id,
        ConversationChannel.WHATSAPP,
    )

    with pytest.raises(MessageConversationNotFoundError):
        await create_message(
            db_session,
            clinic_a.id,
            conversation.id,
            MessageRole.USER,
            "Hello",
        )


@pytest.mark.asyncio
async def test_cannot_list_messages_from_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_clinic(
        db_session,
        ClinicCreate(name="Clinic A", timezone="UTC"),
    )
    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="Clinic B", timezone="UTC"),
    )
    conversation = await create_conversation(
        db_session,
        clinic_b.id,
        ConversationChannel.WHATSAPP,
    )

    with pytest.raises(MessageConversationNotFoundError):
        await list_messages(
            db_session,
            clinic_a.id,
            conversation.id,
        )


@pytest.mark.asyncio
async def test_missing_conversation_raises_error(
    db_session: AsyncSession,
) -> None:
    with pytest.raises(MessageConversationNotFoundError):
        await list_messages(
            db_session,
            uuid4(),
            uuid4(),
        )
