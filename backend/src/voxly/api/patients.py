from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from voxly.api.dependencies import DatabaseSession
from voxly.schemas.patient import PatientCreate, PatientRead
from voxly.services.patient import (
    create_patient as create_patient_service,
)
from voxly.services.patient import (
    get_patient_by_id,
    get_patient_by_phone,
)
from voxly.services.patient import (
    list_patients as list_patients_service,
)

patients_router = APIRouter(
    prefix="/clinics/{clinic_id}/patients",
    tags=["Patients"],
)


@patients_router.post(
    "",
    response_model=PatientRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_patient(
    clinic_id: UUID,
    patient_data: PatientCreate,
    session: DatabaseSession,
) -> PatientRead:
    patient = await create_patient_service(
        session,
        clinic_id,
        patient_data,
    )
    return PatientRead.model_validate(patient)


@patients_router.get("/by-phone", response_model=PatientRead)
async def get_patient_by_phone_number(
    clinic_id: UUID,
    session: DatabaseSession,
    phone: str = Query(..., description="Patient phone number in E.164 format"),
) -> PatientRead:
    patient = await get_patient_by_phone(session, clinic_id, phone)

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    return PatientRead.model_validate(patient)


@patients_router.get("", response_model=list[PatientRead])
async def list_patients(
    clinic_id: UUID,
    session: DatabaseSession,
) -> list[PatientRead]:
    patients = await list_patients_service(session, clinic_id)

    return [PatientRead.model_validate(patient) for patient in patients]


@patients_router.get("/{patient_id}", response_model=PatientRead)
async def get_patient(
    clinic_id: UUID,
    patient_id: UUID,
    session: DatabaseSession,
) -> PatientRead:
    patient = await get_patient_by_id(
        session,
        clinic_id,
        patient_id,
    )

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    return PatientRead.model_validate(patient)
