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
    AppointmentNotFoundError,
    AppointmentStateError,
    DoctorNotFoundError,
    PatientNotFoundError,
    cancel_appointment,
    create_appointment,
    get_appointment_by_id,
    is_doctor_available,
    list_appointments,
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


@pytest.mark.asyncio
async def test_get_appointment_by_id(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    created = await create_appointment(
        db_session,
        clinic.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    appointment = await get_appointment_by_id(
        db_session,
        clinic.id,
        created.id,
    )

    assert appointment is not None
    assert appointment.id == created.id


@pytest.mark.asyncio
async def test_appointment_cannot_be_retrieved_from_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a, doctor, patient = await create_test_resources(db_session)
    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="City Care", timezone="Asia/Kolkata"),
    )

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    created = await create_appointment(
        db_session,
        clinic_a.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    result = await get_appointment_by_id(
        db_session,
        clinic_b.id,
        created.id,
    )

    assert result is None


@pytest.mark.asyncio
async def test_list_appointments_returns_only_clinic_appointments(
    db_session: AsyncSession,
) -> None:
    clinic_a, doctor_a, patient_a = await create_test_resources(db_session)

    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="City Care", timezone="Asia/Kolkata"),
    )
    doctor_b = await create_doctor(
        db_session,
        clinic_b.id,
        DoctorCreate(first_name="Rahul", last_name="Verma"),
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

    appointment_a = await create_appointment(
        db_session,
        clinic_a.id,
        AppointmentCreate(
            doctor_id=doctor_a.id,
            patient_id=patient_a.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    await create_appointment(
        db_session,
        clinic_b.id,
        AppointmentCreate(
            doctor_id=doctor_b.id,
            patient_id=patient_b.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    appointments = await list_appointments(db_session, clinic_a.id)

    assert len(appointments) == 1
    assert appointments[0].id == appointment_a.id


@pytest.mark.asyncio
async def test_cancel_appointment(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    created = await create_appointment(
        db_session,
        clinic.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    cancelled = await cancel_appointment(
        db_session,
        clinic.id,
        created.id,
    )

    assert cancelled.status == AppointmentStatus.CANCELLED.value


@pytest.mark.asyncio
async def test_cancelling_already_cancelled_appointment_is_idempotent(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    created = await create_appointment(
        db_session,
        clinic.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    await cancel_appointment(db_session, clinic.id, created.id)
    cancelled_again = await cancel_appointment(
        db_session,
        clinic.id,
        created.id,
    )

    assert cancelled_again.status == AppointmentStatus.CANCELLED.value


@pytest.mark.asyncio
async def test_cancel_appointment_from_another_clinic_fails(
    db_session: AsyncSession,
) -> None:
    clinic_a, doctor, patient = await create_test_resources(db_session)
    clinic_b = await create_clinic(
        db_session,
        ClinicCreate(name="City Care", timezone="Asia/Kolkata"),
    )

    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    created = await create_appointment(
        db_session,
        clinic_a.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    with pytest.raises(AppointmentNotFoundError):
        await cancel_appointment(db_session, clinic_b.id, created.id)

    assert created.status == AppointmentStatus.SCHEDULED.value


@pytest.mark.asyncio
async def test_completed_appointment_cannot_be_cancelled(
    db_session: AsyncSession,
) -> None:
    clinic, doctor, patient = await create_test_resources(db_session)
    start = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    created = await create_appointment(
        db_session,
        clinic.id,
        AppointmentCreate(
            doctor_id=doctor.id,
            patient_id=patient.id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        ),
    )

    created.status = AppointmentStatus.COMPLETED.value
    await db_session.flush()

    with pytest.raises(AppointmentStateError):
        await cancel_appointment(db_session, clinic.id, created.id)
