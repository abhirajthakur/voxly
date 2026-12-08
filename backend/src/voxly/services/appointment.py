from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.appointment import Appointment
from voxly.models.doctor import Doctor
from voxly.models.enums import AppointmentStatus
from voxly.models.patient import Patient
from voxly.schemas.appointment import AppointmentAvailabilityCheck, AppointmentCreate


class DoctorNotFoundError(Exception):
    """Raised when a doctor does not belong to the requested clinic."""


async def is_doctor_available(
    session: AsyncSession,
    request: AppointmentAvailabilityCheck,
) -> bool:
    doctor_statement = select(Doctor.id).where(
        Doctor.id == request.doctor_id,
        Doctor.clinic_id == request.clinic_id,
    )

    doctor = await session.scalar(doctor_statement)

    if doctor is None:
        raise DoctorNotFoundError("Doctor was not found in the requested clinic")

    overlapping_statement = (
        select(Appointment.id)
        .where(
            Appointment.clinic_id == request.clinic_id,
            Appointment.doctor_id == request.doctor_id,
            Appointment.status.in_(
                [
                    AppointmentStatus.SCHEDULED.value,
                    AppointmentStatus.CONFIRMED.value,
                ]
            ),
            Appointment.start_at < request.end_at,
            Appointment.end_at > request.start_at,
        )
        .limit(1)
    )

    overlapping_appointment = await session.scalar(overlapping_statement)

    return overlapping_appointment is None


class PatientNotFoundError(Exception):
    """Raised when a patient does not belong to the requested clinic."""


class AppointmentConflictError(Exception):
    """Raised when a doctor already has an appointment in this time range."""


def _get_constraint_name(error: IntegrityError) -> str | None:
    """Find the PostgreSQL constraint name in the wrapped driver error."""
    current = error.orig

    while current is not None:
        constraint_name = getattr(current, "constraint_name", None)
        if constraint_name:
            return constraint_name

        current = current.__cause__

    return None


async def create_appointment(
    session: AsyncSession,
    clinic_id: UUID,
    appointment_data: AppointmentCreate,
) -> Appointment:
    availability_request = AppointmentAvailabilityCheck(
        clinic_id=clinic_id,
        doctor_id=appointment_data.doctor_id,
        start_at=appointment_data.start_at,
        end_at=appointment_data.end_at,
    )

    available = await is_doctor_available(
        session,
        availability_request,
    )

    if not available:
        raise AppointmentConflictError(
            "Doctor is not available during the requested time"
        )

    patient_statement = select(Patient.id).where(
        Patient.id == appointment_data.patient_id,
        Patient.clinic_id == clinic_id,
    )
    patient_id = await session.scalar(patient_statement)

    if patient_id is None:
        raise PatientNotFoundError("Patient was not found in the requested clinic")

    appointment = Appointment(
        clinic_id=clinic_id,
        doctor_id=appointment_data.doctor_id,
        patient_id=appointment_data.patient_id,
        start_at=appointment_data.start_at,
        end_at=appointment_data.end_at,
    )

    try:
        async with session.begin_nested():
            session.add(appointment)
            await session.flush()
            await session.refresh(appointment)
    except IntegrityError as error:
        if _get_constraint_name(error) == "ex_appointments_no_doctor_overlap":
            raise AppointmentConflictError(
                "Doctor is not available during the requested time"
            ) from error

        raise

    return appointment
