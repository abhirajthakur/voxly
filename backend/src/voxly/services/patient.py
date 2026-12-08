from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.models.patient import Patient
from voxly.schemas.patient import PatientCreate


async def create_patient(
    session: AsyncSession,
    clinic_id: UUID,
    patient_data: PatientCreate,
) -> Patient:
    patient = Patient(
        clinic_id=clinic_id,
        first_name=patient_data.first_name,
        last_name=patient_data.last_name,
        phone=patient_data.phone,
        email=str(patient_data.email) if patient_data.email else None,
    )

    session.add(patient)
    await session.flush()
    await session.refresh(patient)

    return patient


async def get_patient_by_id(
    session: AsyncSession,
    clinic_id: UUID,
    patient_id: UUID,
) -> Patient | None:
    statement = select(Patient).where(
        Patient.id == patient_id,
        Patient.clinic_id == clinic_id,
    )
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def get_patient_by_phone(
    session: AsyncSession,
    clinic_id: UUID,
    phone: str,
) -> Patient | None:
    statement = select(Patient).where(
        Patient.clinic_id == clinic_id,
        Patient.phone == phone,
    )
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def list_patients(
    session: AsyncSession,
    clinic_id: UUID,
) -> list[Patient]:
    statement = (
        select(Patient)
        .where(Patient.clinic_id == clinic_id)
        .order_by(Patient.first_name, Patient.last_name)
    )
    result = await session.execute(statement)
    return list(result.scalars().all())
