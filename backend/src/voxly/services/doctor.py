from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.doctor import Doctor
from voxly.schemas.doctor import DoctorCreate


async def create_doctor(
    session: AsyncSession,
    clinic_id: UUID,
    doctor_data: DoctorCreate,
) -> Doctor:
    doctor = Doctor(
        clinic_id=clinic_id,
        first_name=doctor_data.first_name,
        last_name=doctor_data.last_name,
        specialty=doctor_data.specialty,
    )

    session.add(doctor)
    await session.flush()
    await session.refresh(doctor)

    return doctor


async def get_doctor_by_id(
    session: AsyncSession,
    clinic_id: UUID,
    doctor_id: UUID,
) -> Doctor | None:
    statement = select(Doctor).where(
        Doctor.id == doctor_id,
        Doctor.clinic_id == clinic_id,
    )

    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def list_doctors(
    session: AsyncSession,
    clinic_id: UUID,
) -> list[Doctor]:
    statement = (
        select(Doctor)
        .where(Doctor.clinic_id == clinic_id)
        .order_by(Doctor.first_name, Doctor.last_name)
    )

    result = await session.execute(statement)
    return list(result.scalars().all())
