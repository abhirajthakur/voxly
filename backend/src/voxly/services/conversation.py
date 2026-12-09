from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.clinic import Clinic
from voxly.models.conversation import Conversation
from voxly.models.enums import ConversationChannel, ConversationStatus
from voxly.models.patient import Patient


class ConversationNotFoundError(Exception):
    """Raised when a conversation does not belong to the requested clinic."""


class ConversationPatientNotFoundError(Exception):
    """Raised when a patient does not belong to the requested clinic."""


class ConversationStateError(Exception):
    """Raised when a conversation cannot transition to the requested state."""


async def create_conversation(
    session: AsyncSession,
    clinic_id: UUID,
    channel: ConversationChannel,
    patient_id: UUID | None = None,
) -> Conversation:
    clinic_statement = select(Clinic.id).where(Clinic.id == clinic_id)
    clinic = await session.scalar(clinic_statement)

    if clinic is None:
        raise ValueError("Clinic not found")

    if patient_id is not None:
        patient_statement = select(Patient.id).where(
            Patient.id == patient_id,
            Patient.clinic_id == clinic_id,
        )
        patient = await session.scalar(patient_statement)

        if patient is None:
            raise ConversationPatientNotFoundError(
                "Patient was not found in the requested clinic"
            )

    conversation = Conversation(
        clinic_id=clinic_id,
        patient_id=patient_id,
        channel=channel.value,
        status=ConversationStatus.ACTIVE.value,
    )

    session.add(conversation)
    await session.flush()
    await session.refresh(conversation)

    return conversation


async def get_conversation_by_id(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
) -> Conversation | None:
    statement = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.clinic_id == clinic_id,
    )

    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def list_conversations(
    session: AsyncSession,
    clinic_id: UUID,
) -> list[Conversation]:
    statement = (
        select(Conversation)
        .where(Conversation.clinic_id == clinic_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id)
    )

    result = await session.execute(statement)
    return list(result.scalars().all())


async def request_human_handoff(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
) -> Conversation:
    conversation = await get_conversation_by_id(
        session,
        clinic_id,
        conversation_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "Conversation was not found in the requested clinic"
        )

    if conversation.status != ConversationStatus.ACTIVE.value:
        raise ConversationStateError(
            f"Cannot request human handoff from status '{conversation.status}'"
        )

    conversation.status = ConversationStatus.WAITING_FOR_HUMAN.value

    await session.flush()
    await session.refresh(conversation)

    return conversation


async def assign_conversation_to_human(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
    assigned_to: str,
) -> Conversation:
    conversation = await get_conversation_by_id(
        session,
        clinic_id,
        conversation_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "Conversation was not found in the requested clinic"
        )

    if conversation.status != ConversationStatus.WAITING_FOR_HUMAN.value:
        raise ConversationStateError(
            f"Cannot assign a conversation with status '{conversation.status}'"
        )

    assigned_to = assigned_to.strip()

    if not assigned_to:
        raise ValueError("Assignee cannot be empty")

    conversation.assigned_to = assigned_to
    conversation.status = ConversationStatus.ASSIGNED_TO_HUMAN.value

    await session.flush()
    await session.refresh(conversation)

    return conversation


async def resume_ai_handling(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
) -> Conversation:
    conversation = await get_conversation_by_id(
        session,
        clinic_id,
        conversation_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "Conversation was not found in the requested clinic"
        )

    if conversation.status not in (
        ConversationStatus.WAITING_FOR_HUMAN.value,
        ConversationStatus.ASSIGNED_TO_HUMAN.value,
    ):
        raise ConversationStateError(
            f"Cannot resume AI handling from status '{conversation.status}'"
        )

    conversation.status = ConversationStatus.ACTIVE.value
    conversation.assigned_to = None

    await session.flush()
    await session.refresh(conversation)

    return conversation


async def close_conversation(
    session: AsyncSession,
    clinic_id: UUID,
    conversation_id: UUID,
) -> Conversation:
    conversation = await get_conversation_by_id(
        session,
        clinic_id,
        conversation_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "Conversation was not found in the requested clinic"
        )

    if conversation.status == ConversationStatus.CLOSED.value:
        return conversation

    conversation.status = ConversationStatus.CLOSED.value
    conversation.closed_at = func.now()

    await session.flush()
    await session.refresh(conversation)

    return conversation
