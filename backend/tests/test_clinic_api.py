from collections.abc import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.db.session import get_db_session
from voxly.main import app


@pytest_asyncio.fixture
async def api_client(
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


@pytest.mark.asyncio
async def test_create_clinic(api_client: AsyncClient) -> None:
    response = await api_client.post(
        "/api/clinics",
        json={
            "name": "City Care Clinic",
            "timezone": "Asia/Kolkata",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["name"] == "City Care Clinic"
    assert data["timezone"] == "Asia/Kolkata"
    assert data["id"] is not None
    assert data["created_at"] is not None


@pytest.mark.asyncio
async def test_get_clinic(api_client: AsyncClient) -> None:
    create_response = await api_client.post(
        "/api/clinics",
        json={
            "name": "Sunrise Clinic",
            "timezone": "UTC",
        },
    )

    clinic_id = create_response.json()["id"]

    response = await api_client.get(f"/api/clinics/{clinic_id}")

    assert response.status_code == 200
    assert response.json()["id"] == clinic_id
    assert response.json()["name"] == "Sunrise Clinic"


@pytest.mark.asyncio
async def test_get_nonexistent_clinic(
    api_client: AsyncClient,
) -> None:
    response = await api_client.get(f"/api/clinics/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Clinic not found"


@pytest.mark.asyncio
async def test_create_clinic_rejects_invalid_timezone(
    api_client: AsyncClient,
) -> None:
    response = await api_client.post(
        "/api/clinics",
        json={
            "name": "Invalid Clinic",
            "timezone": "Not/A_Real_Timezone",
        },
    )

    assert response.status_code == 422
