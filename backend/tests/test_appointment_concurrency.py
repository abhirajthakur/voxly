import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete

from voxly.db.session import SessionFactory
from voxly.models.appointment import Appointment
from voxly.models.clinic import Clinic
from voxly.models.doctor import Doctor
from voxly.models.patient import Patient
from voxly.schemas.appointment import AppointmentCreate
from voxly.schemas.clinic import ClinicCreate
from voxly.schemas.doctor import DoctorCreate
from voxly.schemas.patient import PatientCreate
from voxly.services.appointment import (
    AppointmentConflictError,
    create_appointment,
)
from voxly.services.clinic import create_clinic
from voxly.services.doctor import create_doctor
from voxly.services.patient import create_patient


@pytest.mark.asyncio
async def test_concurrent_bookings_cannot_overlap() -> None:
    # Create shared test data and commit it so independent sessions
    # can see the same clinic, doctor, and patients.
    async with SessionFactory() as setup_session:
        clinic = await create_clinic(
            setup_session,
            ClinicCreate(name="Concurrency Clinic", timezone="UTC"),
        )

        doctor = await create_doctor(
            setup_session,
            clinic.id,
            DoctorCreate(
                first_name="Alex",
                last_name="Morgan",
                specialty="General Medicine",
            ),
        )

        patient_one = await create_patient(
            setup_session,
            clinic.id,
            PatientCreate(
                first_name="Sam",
                last_name="Taylor",
                phone="+14155552671",
            ),
        )

        patient_two = await create_patient(
            setup_session,
            clinic.id,
            PatientCreate(
                first_name="Jamie",
                last_name="Lee",
                phone="+14155552672",
            ),
        )

        await setup_session.commit()

    start_at = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)
    end_at = start_at + timedelta(minutes=30)

    start_event = asyncio.Event()

    async def attempt_booking(patient_id) -> str:
        try:
            async with SessionFactory() as session:
                async with session.begin():
                    await start_event.wait()

                    await create_appointment(
                        session,
                        clinic.id,
                        AppointmentCreate(
                            doctor_id=doctor.id,
                            patient_id=patient_id,
                            start_at=start_at,
                            end_at=end_at,
                        ),
                    )

            return "booked"

        except AppointmentConflictError:
            return "conflict"

    try:
        task_one = asyncio.create_task(attempt_booking(patient_one.id))
        task_two = asyncio.create_task(attempt_booking(patient_two.id))

        # Give both tasks a chance to reach the barrier.
        await asyncio.sleep(0)
        start_event.set()

        results = await asyncio.gather(task_one, task_two)

        assert results.count("booked") == 1
        assert results.count("conflict") == 1

        # Verify that exactly one appointment was persisted.
        async with SessionFactory() as verification_session:
            result = await verification_session.execute(
                Appointment.__table__.select().where(
                    Appointment.clinic_id == clinic.id,
                    Appointment.doctor_id == doctor.id,
                )
            )
            appointments = result.fetchall()

            assert len(appointments) == 1

    finally:
        # This test commits its setup independently, so clean it up
        # explicitly rather than relying on the normal test fixture.
        async with SessionFactory() as cleanup_session:
            await cleanup_session.execute(
                delete(Appointment).where(Appointment.clinic_id == clinic.id)
            )
            await cleanup_session.execute(
                delete(Patient).where(Patient.clinic_id == clinic.id)
            )
            await cleanup_session.execute(
                delete(Doctor).where(Doctor.clinic_id == clinic.id)
            )
            await cleanup_session.execute(delete(Clinic).where(Clinic.id == clinic.id))
            await cleanup_session.commit()
