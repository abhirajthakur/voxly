from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.clinic import Clinic
from voxly.schemas.clinic import ClinicCreate


async def create_clinic(
    session: AsyncSession,
    clinic_data: ClinicCreate,
) -> Clinic:
    clinic = Clinic(
        name=clinic_data.name,
        timezone=clinic_data.timezone,
    )

    session.add(clinic)
    await session.flush()
    await session.refresh(clinic)

    return clinic


async def get_clinic_by_id(
    session: AsyncSession,
    clinic_id: UUID,
) -> Clinic | None:
    return await session.get(Clinic, clinic_id)
