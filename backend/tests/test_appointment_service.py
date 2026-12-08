from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.appointment import Appointment
from voxly.models.enums import AppointmentStatus
from voxly.schemas.appointment import AppointmentAvailabilityCheck, AppointmentCreate
from voxly.schemas.clinic import ClinicCreate
from voxly.schemas.doctor import DoctorCreate
from voxly.schemas.patient import PatientCreate
from voxly.services.appointment import (
    AppointmentConflictError,
    DoctorNotFoundError,
    PatientNotFoundError,
    create_appointment,
    is_doctor_available,
)
from voxly.services.clinic import create_clinic
from voxly.services.doctor import create_doctor
from voxly.services.patient import create_patient


async def create_test_resources(session: AsyncSession):
    clinic = await create_clinic(
        session,
        ClinicCreate(
            name="Sunrise Medical",
            timezone="Asia/Kolkata",
        ),
    )

    doctor = await create_doctor(
        session,
        clinic.id,
        DoctorCreate(
            first_name="Ananya",
            last_name="Sharma",
            specialty="Cardiology",
        ),
    )

    patient = await create_patient(
        session,
        clinic.id,
        PatientCreate(
            first_name="Aarav",
            last_name="Sharma",
            phone="+14155552671",
        ),
    )

    return clinic, doctor, patient


def make_request(clinic_id, doctor_id, start_at, end_at):
    return AppointmentAvailabilityCheck(
        clinic_id=clinic_id,
        doctor_id=doctor_id,
        start_at=start_at,
        end_at=end_at,
    )


@pytest.mark.asyncio
async def test_doctor_is_available_when_no_appointments_exist(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, _ = await create_test_resources(db_session)

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    request = make_request(
        clinic.id,
        doctor.id,
        start,
        start + timedelta(minutes=30),
    )

    result = await is_doctor_available(db_session, request)

    assert result is True


@pytest.mark.asyncio
async def test_overlapping_appointment_makes_doctor_unavailable(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    db_session.add(
        Appointment(
            clinic_id=clinic.id,
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
            status=AppointmentStatus.SCHEDULED.value,
        )
    )
    await db_session.flush()

    request = make_request(
        clinic.id,
        doctor.id,
        start + timedelta(minutes=15),
        start + timedelta(minutes=45),
    )

    result = await is_doctor_available(db_session, request)

    assert result is False


@pytest.mark.asyncio
async def test_adjacent_appointment_is_available(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    db_session.add(
        Appointment(
            clinic_id=clinic.id,
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
            status=AppointmentStatus.SCHEDULED.value,
        )
    )
    await db_session.flush()

    request = make_request(
        clinic.id,
        doctor.id,
        start + timedelta(minutes=30),
        start + timedelta(minutes=60),
    )

    result = await is_doctor_available(db_session, request)

    assert result is True


@pytest.mark.asyncio
async def test_cancelled_appointment_does_not_block_availability(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    db_session.add(
        Appointment(
            clinic_id=clinic.id,
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
            status=AppointmentStatus.CANCELLED.value,
        )
    )
    await db_session.flush()

    request = make_request(
        clinic.id,
        doctor.id,
        start,
        start + timedelta(minutes=30),
    )

    result = await is_doctor_available(db_session, request)

    assert result is True


@pytest.mark.asyncio
async def test_doctor_from_another_clinic_is_not_found(
    db_session: AsyncSession,
) -> None:
    _, doctor, _ = await create_test_resources(db_session)

    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(
            name="City Care",
            timezone="Asia/Kolkata",
        ),
    )

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    request = make_request(
        clinic_b.id,
        doctor.id,
        start,
        start + timedelta(minutes=30),
    )

    with pytest.raises(DoctorNotFoundError):
        await is_doctor_available(db_session, request)


def test_appointment_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError):
        AppointmentAvailabilityCheck(
            clinic_id=UUID("00000000-0000-0000-0000-000000000001"),
            doctor_id=UUID("00000000-0000-0000-0000-000000000002"),
            start_at=datetime(2026, 12, 10, 9, 0),
            end_at=datetime(2026, 12, 10, 9, 30),
        )


def test_appointment_rejects_invalid_time_range() -> None:
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    with pytest.raises(ValueError):
        AppointmentAvailabilityCheck(
            clinic_id=UUID("00000000-0000-0000-0000-000000000001"),
            doctor_id=UUID("00000000-0000-0000-0000-000000000002"),
            start_at=start,
            end_at=start,
        )


@pytest.mark.asyncio
async def test_create_appointment(db_session: AsyncSession) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    appointment = await create_appointment(
        db_session,
        clinic.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    assert appointment.id is not None
    assert appointment.clinic_id == clinic.id
    assert appointment.doctor_id == doctor.id
    assert appointment.patient_id == patient.id
    assert appointment.start_at == start
    assert appointment.status == AppointmentStatus.SCHEDULED.value


@pytest.mark.asyncio
async def test_create_appointment_rejects_overlapping_booking(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    await create_appointment(
        db_session,
        clinic.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    with pytest.raises(AppointmentConflictError):
        await create_appointment(
            db_session,
            clinic.id,
            AppointmentCreate(
                doctor_id=doctor.id,
                patient_id=patient.id,
                start_at=start + timedelta(minutes=15),
                end_at=start + timedelta(minutes=45),
            ),
        )


@pytest.mark.asyncio
async def test_create_appointment_rejects_patient_from_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a, doctor_a, _ = await create_test_resources(db_session)

    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="City Care", timezone="Asia/Kolkata"),
    )
    patient_b = await create_patient(
        db_session,
        clinic_b.id,
        PatientCreate(
            first_name="Maya",
            last_name="Patel",
            phone="+14155552672",
        ),
    )

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    with pytest.raises(PatientNotFoundError):
        await create_appointment(
            db_session,
            clinic_a.id,
            AppointmentCreate(
                doctor_id=doctor_a.id,
                patient_id=patient_b.id,
                start_at=start,
                end_at=start + timedelta(minutes=30),
            ),
        )


@pytest.mark.asyncio
async def test_create_appointment_rejects_doctor_from_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a, _, patient_a = await create_test_resources(db_session)

    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="City Care", timezone="Asia/Kolkata"),
    )
    doctor_b = await create_doctor(
        db_session,
        clinic_b.id,
        DoctorCreate(first_name="Rahul", last_name="Verma"),
    )

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    with pytest.raises(DoctorNotFoundError):
        await create_appointment(
            db_session,
            clinic_a.id,
            AppointmentCreate(
                doctor_id=doctor_b.id,
                patient_id=patient_a.id,
                start_at=start,
                end_at=start + timedelta(minutes=30),
            ),
        )


@pytest.mark.asyncio
async def test_session_remains_usable_after_booking_conflict(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    appointment_data = AppointmentCreate(
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_at=start,
        end_at=start + timedelta(minutes=30),
    )

    await create_appointment(db_session, clinic.id, appointment_data)

    with pytest.raises(AppointmentConflictError):
        await create_appointment(db_session, clinic.id, appointment_data)

    # The failed booking must not invalidate the outer transaction.
    another_patient = await create_patient(
        db_session,
        clinic.id,
        PatientCreate(
            first_name="Maya",
            last_name="Patel",
            phone="+14155552678",
        ),
    )

    assert another_patient.id is not None
