from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    field_validator,
    model_validator,
)


class AppointmentTimeRange(BaseModel):
    start_at: datetime
    end_at: datetime

    @field_validator("start_at", "end_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Appointment times must include a timezone")
        return value

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.end_at <= self.start_at:
            raise ValueError("Appointment end time must be after start time")
        return self


class AppointmentAvailabilityCheck(AppointmentTimeRange):
    clinic_id: UUID
    doctor_id: UUID


class AppointmentCreate(AppointmentTimeRange):
    doctor_id: UUID
    patient_id: UUID


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    clinic_id: UUID
    doctor_id: UUID
    patient_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime


class AppointmentReschedule(AppointmentTimeRange):
    """Request schema for rescheduling an appointment."""
