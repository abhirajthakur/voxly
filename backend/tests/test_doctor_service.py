from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.schemas.clinic import ClinicCreate
from voxly.schemas.doctor import DoctorCreate
from voxly.services.clinic import create_clinic
from voxly.services.doctor import (
    create_doctor,
    get_doctor_by_id,
    list_doctors,
)


async def create_test_clinic(
    session: AsyncSession,
    name: str,
):
    return await create_clinic(
        session,
        ClinicCreate(name=name, timezone="Asia/Kolkata"),
    )


@pytest.mark.asyncio
async def test_create_doctor(db_session: AsyncSession) -> None:
    clinic = await create_test_clinic(db_session, "Sunrise Medical")

    doctor = await create_doctor(
        db_session,
        clinic.id,
        DoctorCreate(
            first_name="Ananya",
            last_name="Sharma",
            specialty="Cardiology",
        ),
    )

    assert doctor.id is not None
    assert doctor.clinic_id == clinic.id
    assert doctor.first_name == "Ananya"
    assert doctor.last_name == "Sharma"
    assert doctor.specialty == "Cardiology"
    assert doctor.created_at is not None


@pytest.mark.asyncio
async def test_get_doctor_by_id(db_session: AsyncSession) -> None:
    clinic = await create_test_clinic(db_session, "City Care")

    created_doctor = await create_doctor(
        db_session,
        clinic.id,
        DoctorCreate(first_name="Rahul", last_name="Verma"),
    )

    doctor = await get_doctor_by_id(
        db_session,
        clinic.id,
        created_doctor.id,
    )

    assert doctor is not None
    assert doctor.id == created_doctor.id


@pytest.mark.asyncio
async def test_doctor_cannot_be_retrieved_from_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_test_clinic(db_session, "Clinic A")
    clinic_b = await create_test_clinic(db_session, "Clinic B")

    doctor = await create_doctor(
        db_session,
        clinic_a.id,
        DoctorCreate(first_name="Meera", last_name="Patel"),
    )

    result = await get_doctor_by_id(
        db_session,
        clinic_b.id,
        doctor.id,
    )

    assert result is None


@pytest.mark.asyncio
async def test_list_doctors_returns_only_clinic_doctors(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_test_clinic(db_session, "Clinic A")
    clinic_b = await create_test_clinic(db_session, "Clinic B")

    doctor_a = await create_doctor(
        db_session,
        clinic_a.id,
        DoctorCreate(first_name="Ananya", last_name="Sharma"),
    )
    await create_doctor(
        db_session,
        clinic_b.id,
        DoctorCreate(first_name="Rahul", last_name="Verma"),
    )

    doctors = await list_doctors(db_session, clinic_a.id)

    assert len(doctors) == 1
    assert doctors[0].id == doctor_a.id
    assert all(doctor.clinic_id == clinic_a.id for doctor in doctors)


@pytest.mark.asyncio
async def test_get_nonexistent_doctor_returns_none(
    db_session: AsyncSession,
) -> None:
    clinic = await create_test_clinic(db_session, "Sunrise Medical")

    doctor = await get_doctor_by_id(
        db_session,
        clinic.id,
        uuid4(),
    )

    assert doctor is None
