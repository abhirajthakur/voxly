from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from voxly.models.enums import ConversationChannel, ConversationStatus


class ConversationCreate(BaseModel):
    channel: ConversationChannel
    patient_id: UUID | None = None


class ConversationAssign(BaseModel):
    assigned_to: str

    @field_validator("assigned_to")
    @classmethod
    def validate_assigned_to(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Assignee cannot be empty.")

        return value


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    clinic_id: UUID
    patient_id: UUID | None
    channel: ConversationChannel
    status: ConversationStatus
    assigned_to: str | None
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None
