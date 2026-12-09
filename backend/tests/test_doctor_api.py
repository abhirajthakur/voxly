from collections.abc import AsyncGenerator

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.db.session import get_db_session
from voxly.main import app


@pytest.fixture
async def doctor_api_client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient]:
    async def override_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db_session

    from httpx import ASGITransport

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_create_doctor(
    doctor_api_client: AsyncClient,
) -> None:
    clinic_response = await doctor_api_client.post(
        "/api/clinics",
        json={
            "name": "City Care",
            "timezone": "Asia/Kolkata",
        },
    )
    clinic_id = clinic_response.json()["id"]

    response = await doctor_api_client.post(
        f"/api/clinics/{clinic_id}/doctors",
        json={
            "first_name": "Ananya",
            "last_name": "Sharma",
            "specialty": "Cardiology",
        },
    )

    assert response.status_code == 201
    assert response.json()["first_name"] == "Ananya"
    assert response.json()["last_name"] == "Sharma"
    assert response.json()["specialty"] == "Cardiology"


@pytest.mark.asyncio
async def test_list_doctors(
    doctor_api_client: AsyncClient,
) -> None:
    clinic_response = await doctor_api_client.post(
        "/api/clinics",
        json={
            "name": "City Care",
            "timezone": "Asia/Kolkata",
        },
    )
    clinic_id = clinic_response.json()["id"]

    for first_name in ("Ananya", "Rahul"):
        await doctor_api_client.post(
            f"/api/clinics/{clinic_id}/doctors",
            json={
                "first_name": first_name,
                "last_name": "Sharma",
            },
        )

    response = await doctor_api_client.get(f"/api/clinics/{clinic_id}/doctors")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert [doctor["first_name"] for doctor in response.json()] == [
        "Ananya",
        "Rahul",
    ]


@pytest.mark.asyncio
async def test_get_doctor(
    doctor_api_client: AsyncClient,
) -> None:
    clinic_response = await doctor_api_client.post(
        "/api/clinics",
        json={
            "name": "City Care",
            "timezone": "Asia/Kolkata",
        },
    )
    clinic_id = clinic_response.json()["id"]

    create_response = await doctor_api_client.post(
        f"/api/clinics/{clinic_id}/doctors",
        json={
            "first_name": "Ananya",
            "last_name": "Sharma",
        },
    )
    doctor_id = create_response.json()["id"]

    response = await doctor_api_client.get(
        f"/api/clinics/{clinic_id}/doctors/{doctor_id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == doctor_id


@pytest.mark.asyncio
async def test_get_doctor_from_another_clinic_returns_404(
    doctor_api_client: AsyncClient,
) -> None:
    clinic_a_response = await doctor_api_client.post(
        "/api/clinics",
        json={
            "name": "Clinic A",
            "timezone": "UTC",
        },
    )
    clinic_b_response = await doctor_api_client.post(
        "/api/clinics",
        json={
            "name": "Clinic B",
            "timezone": "UTC",
        },
    )

    clinic_a_id = clinic_a_response.json()["id"]
    clinic_b_id = clinic_b_response.json()["id"]

    doctor_response = await doctor_api_client.post(
        f"/api/clinics/{clinic_a_id}/doctors",
        json={
            "first_name": "Ananya",
            "last_name": "Sharma",
        },
    )
    doctor_id = doctor_response.json()["id"]

    response = await doctor_api_client.get(
        f"/api/clinics/{clinic_b_id}/doctors/{doctor_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Doctor not found"
