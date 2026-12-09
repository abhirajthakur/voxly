import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.db.session import get_db_session
from voxly.main import app
from voxly.schemas.clinic import ClinicCreate
from voxly.schemas.patient import PatientCreate
from voxly.services.clinic import create_clinic
from voxly.services.patient import create_patient


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession):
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


async def create_test_clinic(db_session: AsyncSession):
    return await create_clinic(
        db_session,
        ClinicCreate(name="Test Clinic", timezone="UTC"),
    )


async def create_test_patient(
    db_session: AsyncSession,
    clinic_id,
):
    return await create_patient(
        db_session,
        clinic_id,
        PatientCreate(
            first_name="Jane",
            last_name="Doe",
            phone="+14155552671",
        ),
    )


@pytest.mark.asyncio
async def test_create_conversation(api_client, db_session):
    clinic = await create_test_clinic(db_session)

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )

    assert response.status_code == 201

    data = response.json()
    assert data["clinic_id"] == str(clinic.id)
    assert data["channel"] == "whatsapp"
    assert data["status"] == "active"
    assert data["patient_id"] is None
    assert data["assigned_to"] is None


@pytest.mark.asyncio
async def test_create_conversation_with_patient(
    api_client,
    db_session,
):
    clinic = await create_test_clinic(db_session)
    patient = await create_test_patient(db_session, clinic.id)

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={
            "channel": "voice",
            "patient_id": str(patient.id),
        },
    )

    assert response.status_code == 201
    assert response.json()["patient_id"] == str(patient.id)


@pytest.mark.asyncio
async def test_list_and_get_conversations(api_client, db_session):
    clinic = await create_test_clinic(db_session)

    created = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = created.json()["id"]

    list_response = await api_client.get(f"/api/clinics/{clinic.id}/conversations")

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    get_response = await api_client.get(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}"
    )

    assert get_response.status_code == 200
    assert get_response.json()["id"] == conversation_id


@pytest.mark.asyncio
async def test_conversation_isolation_between_clinics(
    api_client,
    db_session,
):
    clinic_a = await create_test_clinic(db_session)
    clinic_b = await create_test_clinic(db_session)

    created = await api_client.post(
        f"/api/clinics/{clinic_a.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = created.json()["id"]

    response = await api_client.get(
        f"/api/clinics/{clinic_b.id}/conversations/{conversation_id}"
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_conversation_handoff_lifecycle(
    api_client,
    db_session,
):
    clinic = await create_test_clinic(db_session)

    created = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = created.json()["id"]

    handoff = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/handoff"
    )

    assert handoff.status_code == 200
    assert handoff.json()["status"] == "waiting_for_human"

    assignment = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/assign",
        json={"assigned_to": "staff-001"},
    )

    assert assignment.status_code == 200
    assert assignment.json()["status"] == "assigned_to_human"
    assert assignment.json()["assigned_to"] == "staff-001"

    resume = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/resume"
    )

    assert resume.status_code == 200
    assert resume.json()["status"] == "active"
    assert resume.json()["assigned_to"] is None

    close = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/close"
    )

    assert close.status_code == 200
    assert close.json()["status"] == "closed"
    assert close.json()["closed_at"] is not None


@pytest.mark.asyncio
async def test_cannot_assign_without_handoff(
    api_client,
    db_session,
):
    clinic = await create_test_clinic(db_session)

    created = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = created.json()["id"]

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/assign",
        json={"assigned_to": "staff-001"},
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_cannot_handoff_closed_conversation(
    api_client,
    db_session,
):
    clinic = await create_test_clinic(db_session)

    created = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = created.json()["id"]

    await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/close"
    )

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/handoff"
    )

    assert response.status_code == 409
