from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.db.session import get_db_session
from voxly.main import app


@pytest_asyncio.fixture
async def appointment_api_client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient]:
    async def override_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db_session

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db_session, None)


async def create_test_resources(
    client: AsyncClient,
) -> tuple[str, str, str]:
    clinic_response = await client.post(
        "/api/clinics",
        json={
            "name": "City Care Clinic",
            "timezone": "Asia/Kolkata",
        },
    )
    assert clinic_response.status_code == 201
    clinic_id = clinic_response.json()["id"]

    doctor_response = await client.post(
        f"/api/clinics/{clinic_id}/doctors",
        json={
            "first_name": "Ananya",
            "last_name": "Sharma",
            "specialty": "Cardiology",
        },
    )
    assert doctor_response.status_code == 201
    doctor_id = doctor_response.json()["id"]

    patient_response = await client.post(
        f"/api/clinics/{clinic_id}/patients",
        json={
            "first_name": "Aarav",
            "last_name": "Sharma",
            "phone": "+14155552671",
        },
    )
    assert patient_response.status_code == 201
    patient_id = patient_response.json()["id"]

    return clinic_id, doctor_id, patient_id


def appointment_payload(
    doctor_id: str,
    patient_id: str,
    start_at: datetime,
) -> dict[str, str]:
    return {
        "doctor_id": doctor_id,
        "patient_id": patient_id,
        "start_at": start_at.isoformat(),
        "end_at": (start_at + timedelta(minutes=30)).isoformat(),
    }


@pytest.mark.asyncio
async def test_create_appointment(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_id, doctor_id, patient_id = await create_test_resources(
        appointment_api_client
    )
    start_at = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)

    response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments",
        json=appointment_payload(doctor_id, patient_id, start_at),
    )

    assert response.status_code == 201
    assert response.json()["doctor_id"] == doctor_id
    assert response.json()["patient_id"] == patient_id
    assert response.json()["status"] == "scheduled"


@pytest.mark.asyncio
async def test_check_appointment_availability(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_id, doctor_id, _ = await create_test_resources(appointment_api_client)
    start_at = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)

    response = await appointment_api_client.get(
        f"/api/clinics/{clinic_id}/appointments/availability",
        params={
            "doctor_id": doctor_id,
            "start_at": start_at.isoformat(),
            "end_at": (start_at + timedelta(minutes=30)).isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json() == {"available": True}


@pytest.mark.asyncio
async def test_overlapping_booking_returns_409(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_id, doctor_id, patient_id = await create_test_resources(
        appointment_api_client
    )
    start_at = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)

    first_response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments",
        json=appointment_payload(doctor_id, patient_id, start_at),
    )
    assert first_response.status_code == 201

    second_response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments",
        json=appointment_payload(
            doctor_id,
            patient_id,
            start_at + timedelta(minutes=15),
        ),
    )

    assert second_response.status_code == 409


@pytest.mark.asyncio
async def test_list_and_get_appointments(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_id, doctor_id, patient_id = await create_test_resources(
        appointment_api_client
    )
    start_at = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)

    create_response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments",
        json=appointment_payload(doctor_id, patient_id, start_at),
    )
    appointment_id = create_response.json()["id"]

    list_response = await appointment_api_client.get(
        f"/api/clinics/{clinic_id}/appointments"
    )
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    get_response = await appointment_api_client.get(
        f"/api/clinics/{clinic_id}/appointments/{appointment_id}"
    )
    assert get_response.status_code == 200
    assert get_response.json()["id"] == appointment_id


@pytest.mark.asyncio
async def test_cancel_appointment(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_id, doctor_id, patient_id = await create_test_resources(
        appointment_api_client
    )
    start_at = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)

    create_response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments",
        json=appointment_payload(doctor_id, patient_id, start_at),
    )
    appointment_id = create_response.json()["id"]

    response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments/{appointment_id}/cancel"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_reschedule_appointment(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_id, doctor_id, patient_id = await create_test_resources(
        appointment_api_client
    )
    original_start = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)
    new_start = original_start + timedelta(hours=2)

    create_response = await appointment_api_client.post(
        f"/api/clinics/{clinic_id}/appointments",
        json=appointment_payload(doctor_id, patient_id, original_start),
    )
    appointment_id = create_response.json()["id"]

    response = await appointment_api_client.patch(
        f"/api/clinics/{clinic_id}/appointments/{appointment_id}/reschedule",
        json={
            "start_at": new_start.isoformat(),
            "end_at": (new_start + timedelta(minutes=30)).isoformat(),
        },
    )

    assert response.status_code == 200

    returned_start = datetime.fromisoformat(response.json()["start_at"])
    assert returned_start == new_start


@pytest.mark.asyncio
async def test_appointment_from_another_clinic_returns_404(
    appointment_api_client: AsyncClient,
) -> None:
    clinic_a_id, doctor_id, patient_id = await create_test_resources(
        appointment_api_client
    )
    original_start = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)

    create_response = await appointment_api_client.post(
        f"/api/clinics/{clinic_a_id}/appointments",
        json=appointment_payload(doctor_id, patient_id, original_start),
    )
    appointment_id = create_response.json()["id"]

    clinic_b_response = await appointment_api_client.post(
        "/api/clinics",
        json={
            "name": "Other Clinic",
            "timezone": "UTC",
        },
    )
    clinic_b_id = clinic_b_response.json()["id"]

    response = await appointment_api_client.get(
        f"/api/clinics/{clinic_b_id}/appointments/{appointment_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Appointment not found"
