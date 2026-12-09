from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from voxly.api.dependencies import DatabaseSession
from voxly.schemas.appointment import (
    AppointmentAvailabilityCheck,
    AppointmentCreate,
    AppointmentRead,
    AppointmentReschedule,
    AppointmentTimeRange,
)
from voxly.services.appointment import (
    AppointmentConflictError,
    AppointmentNotFoundError,
    AppointmentStateError,
    DoctorNotFoundError,
    PatientNotFoundError,
    get_appointment_by_id,
    is_doctor_available,
)
from voxly.services.appointment import (
    cancel_appointment as cancel_appointment_service,
)
from voxly.services.appointment import (
    create_appointment as create_appointment_service,
)
from voxly.services.appointment import (
    list_appointments as list_appointments_service,
)
from voxly.services.appointment import (
    reschedule_appointment as reschedule_appointment_service,
)

appointments_router = APIRouter(
    prefix="/clinics/{clinic_id}/appointments",
    tags=["Appointments"],
)


@appointments_router.post(
    "",
    response_model=AppointmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_appointment(
    clinic_id: UUID,
    appointment_data: AppointmentCreate,
    session: DatabaseSession,
) -> AppointmentRead:
    try:
        appointment = await create_appointment_service(
            session,
            clinic_id,
            appointment_data,
        )
    except DoctorNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found in this clinic",
        ) from error
    except PatientNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found in this clinic",
        ) from error
    except AppointmentConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return AppointmentRead.model_validate(appointment)


@appointments_router.get("/availability")
async def check_appointment_availability(
    clinic_id: UUID,
    doctor_id: UUID,
    time_range: Annotated[AppointmentTimeRange, Depends()],
    session: DatabaseSession,
) -> dict[str, bool]:
    request = AppointmentAvailabilityCheck(
        clinic_id=clinic_id,
        doctor_id=doctor_id,
        start_at=time_range.start_at,
        end_at=time_range.end_at,
    )

    try:
        available = await is_doctor_available(session, request)
    except DoctorNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found in this clinic",
        ) from error

    return {"available": available}


@appointments_router.get("", response_model=list[AppointmentRead])
async def list_appointments(
    clinic_id: UUID,
    session: DatabaseSession,
) -> list[AppointmentRead]:
    appointments = await list_appointments_service(session, clinic_id)

    return [AppointmentRead.model_validate(appointment) for appointment in appointments]


@appointments_router.get("/{appointment_id}", response_model=AppointmentRead)
async def get_appointment(
    clinic_id: UUID,
    appointment_id: UUID,
    session: DatabaseSession,
) -> AppointmentRead:
    appointment = await get_appointment_by_id(
        session,
        clinic_id,
        appointment_id,
    )

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        )

    return AppointmentRead.model_validate(appointment)


@appointments_router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentRead,
)
async def cancel_appointment(
    clinic_id: UUID,
    appointment_id: UUID,
    session: DatabaseSession,
) -> AppointmentRead:
    try:
        appointment = await cancel_appointment_service(
            session,
            clinic_id,
            appointment_id,
        )
    except AppointmentNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        ) from error
    except AppointmentStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return AppointmentRead.model_validate(appointment)


@appointments_router.patch(
    "/{appointment_id}/reschedule",
    response_model=AppointmentRead,
)
async def reschedule_appointment(
    clinic_id: UUID,
    appointment_id: UUID,
    new_time: AppointmentReschedule,
    session: DatabaseSession,
) -> AppointmentRead:
    try:
        appointment = await reschedule_appointment_service(
            session,
            clinic_id,
            appointment_id,
            new_time,
        )
    except AppointmentNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        ) from error
    except AppointmentConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except AppointmentStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return AppointmentRead.model_validate(appointment)
