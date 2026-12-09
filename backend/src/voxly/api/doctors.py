from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from voxly.api.dependencies import DatabaseSession
from voxly.schemas.doctor import DoctorCreate, DoctorRead
from voxly.services.doctor import (
    create_doctor as create_doctor_service,
)
from voxly.services.doctor import (
    get_doctor_by_id,
)
from voxly.services.doctor import (
    list_doctors as list_doctors_service,
)

doctors_router = APIRouter(
    prefix="/clinics/{clinic_id}/doctors",
    tags=["Doctors"],
)


@doctors_router.post(
    "",
    response_model=DoctorRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_doctor(
    clinic_id: UUID,
    doctor_data: DoctorCreate,
    session: DatabaseSession,
) -> DoctorRead:
    doctor = await create_doctor_service(
        session,
        clinic_id,
        doctor_data,
    )
    return DoctorRead.model_validate(doctor)


@doctors_router.get("", response_model=list[DoctorRead])
async def list_doctors(
    clinic_id: UUID,
    session: DatabaseSession,
) -> list[DoctorRead]:
    doctors = await list_doctors_service(session, clinic_id)

    return [DoctorRead.model_validate(doctor) for doctor in doctors]


@doctors_router.get("/{doctor_id}", response_model=DoctorRead)
async def get_doctor(
    clinic_id: UUID,
    doctor_id: UUID,
    session: DatabaseSession,
) -> DoctorRead:
    doctor = await get_doctor_by_id(
        session,
        clinic_id,
        doctor_id,
    )

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    return DoctorRead.model_validate(doctor)
