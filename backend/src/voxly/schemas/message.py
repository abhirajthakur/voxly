from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from voxly.models.enums import MessageRole


class MessageCreate(BaseModel):
    role: MessageRole
    content: str

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be empty.")

        return value


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: MessageRole
    content: str
    created_at: datetime
