from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.appointment import Appointment
from voxly.models.doctor import Doctor
from voxly.models.enums import AppointmentStatus
from voxly.models.patient import Patient
from voxly.schemas.appointment import (
    AppointmentAvailabilityCheck,
    AppointmentCreate,
    AppointmentReschedule,
)


class DoctorNotFoundError(Exception):
    """Raised when a doctor does not belong to the requested clinic."""


class PatientNotFoundError(Exception):
    """Raised when a patient does not belong to the requested clinic."""


class AppointmentConflictError(Exception):
    """Raised when a doctor already has an appointment in this time range."""


class AppointmentNotFoundError(Exception):
    """Raised when an appointment does not belong to the requested clinic."""


class AppointmentStateError(Exception):
    """Raised when an appointment cannot transition to the requested state."""


def _get_constraint_name(error: IntegrityError) -> str | None:
    """Find the PostgreSQL constraint name in the wrapped driver error."""
    current = error.orig

    while current is not None:
        constraint_name = getattr(current, "constraint_name", None)
        if constraint_name:
            return constraint_name

        current = current.__cause__

    return None


async def is_doctor_available(
    session: AsyncSession,
    request: AppointmentAvailabilityCheck,
    exclude_appointment_id: UUID | None = None,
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

    if exclude_appointment_id is not None:
        overlapping_statement = overlapping_statement.where(
            Appointment.id != exclude_appointment_id
        )

    overlapping_appointment = await session.scalar(overlapping_statement)

    return overlapping_appointment is None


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

    available = await is_doctor_available(session, availability_request)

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


async def get_appointment_by_id(
    session: AsyncSession,
    clinic_id: UUID,
    appointment_id: UUID,
) -> Appointment | None:
    statement = select(Appointment).where(
        Appointment.id == appointment_id,
        Appointment.clinic_id == clinic_id,
    )

    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def list_appointments(
    session: AsyncSession,
    clinic_id: UUID,
) -> list[Appointment]:
    statement = (
        select(Appointment)
        .where(Appointment.clinic_id == clinic_id)
        .order_by(Appointment.start_at, Appointment.id)
    )

    result = await session.execute(statement)
    return list(result.scalars().all())


async def cancel_appointment(
    session: AsyncSession,
    clinic_id: UUID,
    appointment_id: UUID,
) -> Appointment:
    appointment = await get_appointment_by_id(
        session,
        clinic_id,
        appointment_id,
    )

    if appointment is None:
        raise AppointmentNotFoundError(
            "Appointment was not found in the requested clinic"
        )

    if appointment.status == AppointmentStatus.CANCELLED.value:
        return appointment

    if appointment.status not in (
        AppointmentStatus.SCHEDULED.value,
        AppointmentStatus.CONFIRMED.value,
    ):
        raise AppointmentStateError(
            f"Cannot cancel an appointment with status '{appointment.status}'"
        )

    appointment.status = AppointmentStatus.CANCELLED.value

    await session.flush()
    await session.refresh(appointment)

    return appointment


async def reschedule_appointment(
    session: AsyncSession,
    clinic_id: UUID,
    appointment_id: UUID,
    new_time: AppointmentReschedule,
) -> Appointment:
    appointment = await get_appointment_by_id(
        session,
        clinic_id,
        appointment_id,
    )

    if appointment is None:
        raise AppointmentNotFoundError(
            "Appointment was not found in the requested clinic"
        )

    if appointment.status not in (
        AppointmentStatus.SCHEDULED.value,
        AppointmentStatus.CONFIRMED.value,
    ):
        raise AppointmentStateError(
            f"Cannot reschedule an appointment with status '{appointment.status}'"
        )

    availability_request = AppointmentAvailabilityCheck(
        clinic_id=clinic_id,
        doctor_id=appointment.doctor_id,
        start_at=new_time.start_at,
        end_at=new_time.end_at,
    )

    available = await is_doctor_available(
        session,
        availability_request,
        exclude_appointment_id=appointment.id,
    )

    if not available:
        raise AppointmentConflictError(
            "Doctor is not available during the requested time"
        )

    try:
        async with session.begin_nested():
            appointment.start_at = new_time.start_at
            appointment.end_at = new_time.end_at

            await session.flush()
            await session.refresh(appointment)

    except IntegrityError as error:
        if _get_constraint_name(error) == "ex_appointments_no_doctor_overlap":
            raise AppointmentConflictError(
                "Doctor is not available during the requested time"
            ) from error

        raise

    return appointment
