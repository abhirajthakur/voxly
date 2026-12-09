from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from voxly.api.dependencies import DatabaseSession
from voxly.schemas.clinic import ClinicCreate, ClinicRead
from voxly.services.clinic import (
    create_clinic as create_clinic_service,
)
from voxly.services.clinic import get_clinic_by_id

clinics_router = APIRouter(prefix="/clinics", tags=["Clinics"])


@clinics_router.post(
    "",
    response_model=ClinicRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_clinic(
    clinic_data: ClinicCreate,
    session: DatabaseSession,
) -> ClinicRead:
    clinic = await create_clinic_service(
        session,
        clinic_data,
    )
    return ClinicRead.model_validate(clinic)


@clinics_router.get("/{clinic_id}", response_model=ClinicRead)
async def get_clinic(
    clinic_id: UUID,
    session: DatabaseSession,
) -> ClinicRead:
    clinic = await get_clinic_by_id(session, clinic_id)

    if clinic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clinic not found",
        )

    return ClinicRead.model_validate(clinic)
