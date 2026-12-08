from datetime import datetime
from uuid import UUID

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PatientCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=2, max_length=32)
    email: EmailStr | None = None

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty")
        return value

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        try:
            parsed = phonenumbers.parse(value, None)
        except NumberParseException:
            raise ValueError(
                "Phone number must include an international country code"
            ) from None

        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Invalid phone number")

        return phonenumbers.format_number(parsed, PhoneNumberFormat.E164)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: EmailStr | None) -> EmailStr | None:
        if value is None:
            return None
        return value


class PatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    clinic_id: UUID
    first_name: str
    last_name: str
    phone: str
    email: str | None
    created_at: datetime
    updated_at: datetime
