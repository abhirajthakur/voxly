from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.schemas.clinic import ClinicCreate
from voxly.services.clinic import create_clinic, get_clinic_by_id


@pytest.mark.asyncio
async def test_create_clinic(db_session: AsyncSession) -> None:
    clinic_data = ClinicCreate(
        name="Sunrise Medical",
        timezone="Asia/Kolkata",
    )

    clinic = await create_clinic(db_session, clinic_data)

    assert clinic.id is not None
    assert clinic.name == "Sunrise Medical"
    assert clinic.timezone == "Asia/Kolkata"
    assert clinic.created_at is not None
    assert clinic.updated_at is not None


@pytest.mark.asyncio
async def test_get_clinic_by_id(db_session: AsyncSession) -> None:
    clinic_data = ClinicCreate(
        name="City Care Clinic",
        timezone="Asia/Kolkata",
    )
    created_clinic = await create_clinic(db_session, clinic_data)

    clinic = await get_clinic_by_id(db_session, created_clinic.id)

    assert clinic is not None
    assert clinic.id == created_clinic.id
    assert clinic.name == "City Care Clinic"


@pytest.mark.asyncio
async def test_get_nonexistent_clinic_returns_none(
    db_session: AsyncSession,
) -> None:
    clinic = await get_clinic_by_id(db_session, uuid4())

    assert clinic is None


def test_clinic_rejects_invalid_timezone() -> None:
    with pytest.raises(ValueError):
        ClinicCreate(
            name="Invalid Clinic",
            timezone="Not/A/Real_Timezone",
        )
