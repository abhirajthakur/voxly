from collections.abc import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.db.session import get_db_session
from voxly.main import app


@pytest_asyncio.fixture
async def patient_api_client(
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


async def create_test_clinic(client: AsyncClient) -> str:
    response = await client.post(
        "/api/clinics",
        json={
            "name": "City Care Clinic",
            "timezone": "Asia/Kolkata",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.mark.asyncio
async def test_create_patient(
    patient_api_client: AsyncClient,
) -> None:
    clinic_id = await create_test_clinic(patient_api_client)

    response = await patient_api_client.post(
        f"/api/clinics/{clinic_id}/patients",
        json={
            "first_name": "Aarav",
            "last_name": "Sharma",
            "phone": "+14155552671",
            "email": "aarav@example.com",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["first_name"] == "Aarav"
    assert data["last_name"] == "Sharma"
    assert data["phone"] == "+14155552671"
    assert data["email"] == "aarav@example.com"
    assert data["id"] is not None


@pytest.mark.asyncio
async def test_get_patient(
    patient_api_client: AsyncClient,
) -> None:
    clinic_id = await create_test_clinic(patient_api_client)

    create_response = await patient_api_client.post(
        f"/api/clinics/{clinic_id}/patients",
        json={
            "first_name": "Aarav",
            "last_name": "Sharma",
            "phone": "+14155552671",
        },
    )
    patient_id = create_response.json()["id"]

    response = await patient_api_client.get(
        f"/api/clinics/{clinic_id}/patients/{patient_id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == patient_id


@pytest.mark.asyncio
async def test_list_patients(
    patient_api_client: AsyncClient,
) -> None:
    clinic_id = await create_test_clinic(patient_api_client)

    for first_name, phone in (
        ("Aarav", "+14155552671"),
        ("Maya", "+14155552672"),
    ):
        await patient_api_client.post(
            f"/api/clinics/{clinic_id}/patients",
            json={
                "first_name": first_name,
                "last_name": "Sharma",
                "phone": phone,
            },
        )

    response = await patient_api_client.get(f"/api/clinics/{clinic_id}/patients")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert [patient["first_name"] for patient in response.json()] == [
        "Aarav",
        "Maya",
    ]


@pytest.mark.asyncio
async def test_get_patient_by_phone(
    patient_api_client: AsyncClient,
) -> None:
    clinic_id = await create_test_clinic(patient_api_client)
    phone = "+14155552671"

    await patient_api_client.post(
        f"/api/clinics/{clinic_id}/patients",
        json={
            "first_name": "Aarav",
            "last_name": "Sharma",
            "phone": phone,
        },
    )

    response = await patient_api_client.get(
        f"/api/clinics/{clinic_id}/patients/by-phone",
        params={"phone": phone},
    )

    assert response.status_code == 200
    assert response.json()["phone"] == phone


@pytest.mark.asyncio
async def test_get_patient_by_unknown_phone_returns_404(
    patient_api_client: AsyncClient,
) -> None:
    clinic_id = await create_test_clinic(patient_api_client)

    response = await patient_api_client.get(
        f"/api/clinics/{clinic_id}/patients/by-phone",
        params={"phone": "+14155552671"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found"


@pytest.mark.asyncio
async def test_patient_cannot_be_retrieved_from_another_clinic(
    patient_api_client: AsyncClient,
) -> None:
    clinic_a_id = await create_test_clinic(patient_api_client)

    clinic_b_response = await patient_api_client.post(
        "/api/clinics",
        json={
            "name": "Other Clinic",
            "timezone": "UTC",
        },
    )
    clinic_b_id = clinic_b_response.json()["id"]

    create_response = await patient_api_client.post(
        f"/api/clinics/{clinic_a_id}/patients",
        json={
            "first_name": "Aarav",
            "last_name": "Sharma",
            "phone": "+14155552671",
        },
    )
    patient_id = create_response.json()["id"]

    response = await patient_api_client.get(
        f"/api/clinics/{clinic_b_id}/patients/{patient_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found"


@pytest.mark.asyncio
async def test_get_nonexistent_patient_returns_404(
    patient_api_client: AsyncClient,
) -> None:
    clinic_id = await create_test_clinic(patient_api_client)

    response = await patient_api_client.get(
        f"/api/clinics/{clinic_id}/patients/{uuid4()}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found"
