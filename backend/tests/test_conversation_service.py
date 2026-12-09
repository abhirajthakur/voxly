from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.enums import ConversationChannel, ConversationStatus
from voxly.schemas.clinic import ClinicCreate
from voxly.schemas.patient import PatientCreate
from voxly.services.clinic import create_clinic
from voxly.services.conversation import (
    ConversationNotFoundError,
    ConversationPatientNotFoundError,
    ConversationStateError,
    assign_conversation_to_human,
    close_conversation,
    create_conversation,
    get_conversation_by_id,
    list_conversations,
    request_human_handoff,
    resume_ai_handling,
)
from voxly.services.patient import create_patient


@pytest.mark.asyncio
async def test_create_conversation(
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

    assert conversation.clinic_id == clinic.id
    assert conversation.patient_id is None
    assert conversation.channel == "whatsapp"
    assert conversation.status == ConversationStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_create_conversation_with_patient(
    db_session: AsyncSession,
) -> None:
    clinic = await create_clinic(
        db_session,
        ClinicCreate(name="Test Clinic", timezone="UTC"),
    )
    patient = await create_patient(
        db_session,
        clinic.id,
        PatientCreate(
            first_name="Aarav",
            last_name="Sharma",
            phone="+14155552671",
        ),
    )

    conversation = await create_conversation(
        db_session,
        clinic.id,
        ConversationChannel.VOICE,
        patient.id,
    )

    assert conversation.patient_id == patient.id
    assert conversation.channel == "voice"


@pytest.mark.asyncio
async def test_cannot_associate_patient_from_another_clinic(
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
    patient = await create_patient(
        db_session,
        clinic_b.id,
        PatientCreate(
            first_name="Aarav",
            last_name="Sharma",
            phone="+14155552671",
        ),
    )

    with pytest.raises(ConversationPatientNotFoundError):
        await create_conversation(
            db_session,
            clinic_a.id,
            ConversationChannel.WHATSAPP,
            patient.id,
        )


@pytest.mark.asyncio
async def test_get_conversation_is_clinic_scoped(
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

    result = await get_conversation_by_id(
        db_session,
        uuid4(),
        conversation.id,
    )

    assert result is None


@pytest.mark.asyncio
async def test_list_conversations_is_clinic_scoped(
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

    await create_conversation(
        db_session,
        clinic_a.id,
        ConversationChannel.WHATSAPP,
    )
    await create_conversation(
        db_session,
        clinic_b.id,
        ConversationChannel.VOICE,
    )

    conversations = await list_conversations(db_session, clinic_a.id)

    assert len(conversations) == 1
    assert conversations[0].clinic_id == clinic_a.id


@pytest.mark.asyncio
async def test_human_handoff_lifecycle(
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

    conversation = await request_human_handoff(
        db_session,
        clinic.id,
        conversation.id,
    )
    assert conversation.status == ConversationStatus.WAITING_FOR_HUMAN.value

    conversation = await assign_conversation_to_human(
        db_session,
        clinic.id,
        conversation.id,
        "staff-001",
    )
    assert conversation.status == ConversationStatus.ASSIGNED_TO_HUMAN.value
    assert conversation.assigned_to == "staff-001"

    conversation = await resume_ai_handling(
        db_session,
        clinic.id,
        conversation.id,
    )
    assert conversation.status == ConversationStatus.ACTIVE.value
    assert conversation.assigned_to is None


@pytest.mark.asyncio
async def test_cannot_assign_without_handoff(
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

    with pytest.raises(ConversationStateError):
        await assign_conversation_to_human(
            db_session,
            clinic.id,
            conversation.id,
            "staff-001",
        )


@pytest.mark.asyncio
async def test_close_conversation(
    db_session: AsyncSession,
) -> None:
    clinic = await create_clinic(
        db_session,
        ClinicCreate(name="Test Clinic", timezone="UTC"),
    )
    conversation = await create_conversation(
        db_session,
        clinic.id,
        ConversationChannel.VOICE,
    )

    conversation = await close_conversation(
        db_session,
        clinic.id,
        conversation.id,
    )

    assert conversation.status == ConversationStatus.CLOSED.value
    assert conversation.closed_at is not None

    # Closing an already closed conversation is safe.
    conversation = await close_conversation(
        db_session,
        clinic.id,
        conversation.id,
    )
    assert conversation.status == ConversationStatus.CLOSED.value


@pytest.mark.asyncio
async def test_cannot_resume_closed_conversation(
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
    await close_conversation(db_session, clinic.id, conversation.id)

    with pytest.raises(ConversationStateError):
        await resume_ai_handling(
            db_session,
            clinic.id,
            conversation.id,
        )


@pytest.mark.asyncio
async def test_missing_conversation_raises_error(
    db_session: AsyncSession,
) -> None:
    with pytest.raises(ConversationNotFoundError):
        await close_conversation(
            db_session,
            uuid4(),
            uuid4(),
        )
