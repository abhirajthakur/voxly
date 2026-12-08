from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.schemas.clinic import ClinicCreate
from voxly.schemas.patient import PatientCreate
from voxly.services.clinic import create_clinic
from voxly.services.patient import (
    create_patient,
    get_patient_by_id,
    get_patient_by_phone,
    list_patients,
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
async def test_create_patient(db_session: AsyncSession) -> None:
    clinic = await create_test_clinic(db_session, "Sunrise Medical")

    patient = await create_patient(
        db_session,
        clinic.id,
        PatientCreate(
            first_name="Aarav",
            last_name="Sharma",
            phone="+1 415 555 2671",
            email="aarav@example.com",
        ),
    )

    assert patient.id is not None
    assert patient.clinic_id == clinic.id
    assert patient.first_name == "Aarav"
    assert patient.phone == "+14155552671"
    assert patient.email == "aarav@example.com"
    assert patient.created_at is not None


@pytest.mark.asyncio
async def test_get_patient_by_id(db_session: AsyncSession) -> None:
    clinic = await create_test_clinic(db_session, "City Care")
    created = await create_patient(
        db_session,
        clinic.id,
        PatientCreate(
            first_name="Maya",
            last_name="Patel",
            phone="+14155552672",
        ),
    )

    patient = await get_patient_by_id(db_session, clinic.id, created.id)

    assert patient is not None
    assert patient.id == created.id


@pytest.mark.asyncio
async def test_patient_cannot_be_retrieved_from_another_clinic(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_test_clinic(db_session, "Clinic A")
    clinic_b = await create_test_clinic(db_session, "Clinic B")
    created = await create_patient(
        db_session,
        clinic_a.id,
        PatientCreate(
            first_name="Maya",
            last_name="Patel",
            phone="+14155552673",
        ),
    )

    patient = await get_patient_by_id(db_session, clinic_b.id, created.id)

    assert patient is None


@pytest.mark.asyncio
async def test_get_patient_by_phone(db_session: AsyncSession) -> None:
    clinic = await create_test_clinic(db_session, "Sunrise Medical")
    created = await create_patient(
        db_session,
        clinic.id,
        PatientCreate(
            first_name="Rohan",
            last_name="Mehta",
            phone="+14155552674",
        ),
    )

    patient = await get_patient_by_phone(
        db_session,
        clinic.id,
        "+14155552674",
    )

    assert patient is not None
    assert patient.id == created.id


@pytest.mark.asyncio
async def test_patient_phone_lookup_is_clinic_scoped(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_test_clinic(db_session, "Clinic A")
    clinic_b = await create_test_clinic(db_session, "Clinic B")
    await create_patient(
        db_session,
        clinic_a.id,
        PatientCreate(
            first_name="Rohan",
            last_name="Mehta",
            phone="+14155552675",
        ),
    )

    patient = await get_patient_by_phone(
        db_session,
        clinic_b.id,
        "+14155552675",
    )

    assert patient is None


@pytest.mark.asyncio
async def test_list_patients_returns_only_clinic_patients(
    db_session: AsyncSession,
) -> None:
    clinic_a = await create_test_clinic(db_session, "Clinic A")
    clinic_b = await create_test_clinic(db_session, "Clinic B")
    patient_a = await create_patient(
        db_session,
        clinic_a.id,
        PatientCreate(
            first_name="Ananya",
            last_name="Sharma",
            phone="+14155552676",
        ),
    )
    await create_patient(
        db_session,
        clinic_b.id,
        PatientCreate(
            first_name="Rahul",
            last_name="Verma",
            phone="+14155552677",
        ),
    )

    patients = await list_patients(db_session, clinic_a.id)

    assert len(patients) == 1
    assert patients[0].id == patient_a.id
    assert all(patient.clinic_id == clinic_a.id for patient in patients)


@pytest.mark.asyncio
async def test_get_nonexistent_patient_returns_none(
    db_session: AsyncSession,
) -> None:
    clinic = await create_test_clinic(db_session, "Sunrise Medical")

    patient = await get_patient_by_id(db_session, clinic.id, uuid4())

    assert patient is None


def test_patient_phone_is_normalized_to_e164() -> None:
    patient = PatientCreate(
        first_name="Aarav",
        last_name="Sharma",
        phone="+1 (415) 555-2671",
    )

    assert patient.phone == "+14155552671"


def test_patient_rejects_invalid_phone_number() -> None:
    with pytest.raises(ValueError):
        PatientCreate(
            first_name="Aarav",
            last_name="Sharma",
            phone="not-a-phone-number",
        )
