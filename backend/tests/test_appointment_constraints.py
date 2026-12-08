import pytest
from sqlalchemy.exc import IntegrityError

from tests.appointment_helpers import (
    appointment_time,
    create_appointment_context,
    make_appointment,
)
from voxly.db.session import SessionFactory
from voxly.models import Appointment
from voxly.models.doctor import Doctor


@pytest.mark.asyncio
async def test_overlapping_appointments_for_same_doctor_are_rejected():
    async with SessionFactory() as session:
        clinic, doctor, patient = await create_appointment_context(session)

        session.add(
            make_appointment(
                clinic,
                doctor,
                patient,
                appointment_time(10),
                appointment_time(11),
            )
        )
        await session.flush()

        session.add(
            make_appointment(
                clinic,
                doctor,
                patient,
                appointment_time(10, 30),
                appointment_time(11, 30),
            )
        )

        with pytest.raises(IntegrityError):
            await session.flush()

        await session.rollback()


@pytest.mark.asyncio
async def test_adjacent_appointments_are_allowed():
    async with SessionFactory() as session:
        clinic, doctor, patient = await create_appointment_context(session)

        session.add_all(
            [
                make_appointment(
                    clinic,
                    doctor,
                    patient,
                    appointment_time(10),
                    appointment_time(10, 30),
                ),
                make_appointment(
                    clinic,
                    doctor,
                    patient,
                    appointment_time(10, 30),
                    appointment_time(11),
                ),
            ]
        )

        await session.commit()


@pytest.mark.asyncio
async def test_different_doctors_can_have_overlapping_appointments():
    async with SessionFactory() as session:
        clinic, doctor, patient = await create_appointment_context(session)

        second_doctor = Doctor(
            clinic_id=clinic.id,
            first_name="Another",
            last_name="Doctor",
        )
        session.add(second_doctor)
        await session.flush()

        session.add_all(
            [
                make_appointment(
                    clinic,
                    doctor,
                    patient,
                    appointment_time(10),
                    appointment_time(11),
                ),
                make_appointment(
                    clinic,
                    second_doctor,
                    patient,
                    appointment_time(10),
                    appointment_time(11),
                ),
            ]
        )

        await session.commit()


@pytest.mark.asyncio
async def test_cancelled_appointment_does_not_block_time_slot():
    async with SessionFactory() as session:
        clinic, doctor, patient = await create_appointment_context(session)

        session.add(
            make_appointment(
                clinic,
                doctor,
                patient,
                appointment_time(10),
                appointment_time(11),
                status="cancelled",
            )
        )
        session.add(
            make_appointment(
                clinic,
                doctor,
                patient,
                appointment_time(10),
                appointment_time(11),
            )
        )

        await session.commit()


@pytest.mark.asyncio
async def test_cross_clinic_patient_reference_is_rejected():
    async with SessionFactory() as session:
        clinic_a, doctor_a, patient_a = await create_appointment_context(session)  # noqa: RUF059
        clinic_b, doctor_b, patient_b = await create_appointment_context(session)  # noqa: RUF059

        session.add(
            Appointment(
                clinic_id=clinic_a.id,
                doctor_id=doctor_a.id,
                patient_id=patient_b.id,
                start_at=appointment_time(10),
                end_at=appointment_time(11),
            )
        )

        with pytest.raises(IntegrityError):
            await session.flush()

        await session.rollback()


@pytest.mark.asyncio
async def test_cross_clinic_doctor_reference_is_rejected():
    async with SessionFactory() as session:
        clinic_a, doctor_a, patient_a = await create_appointment_context(session)  # noqa: RUF059
        clinic_b, doctor_b, patient_b = await create_appointment_context(session)  # noqa: RUF059

        session.add(
            Appointment(
                clinic_id=clinic_a.id,
                doctor_id=doctor_b.id,
                patient_id=patient_a.id,
                start_at=appointment_time(10),
                end_at=appointment_time(11),
            )
        )

        with pytest.raises(IntegrityError):
            await session.flush()

        await session.rollback()
