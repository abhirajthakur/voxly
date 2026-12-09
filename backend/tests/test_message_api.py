from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from voxly.db.session import get_db_session
from voxly.main import app
from voxly.models.message import Message
from voxly.schemas.clinic import ClinicCreate
from voxly.services.clinic import create_clinic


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


@pytest.mark.asyncio
async def test_create_message(api_client, db_session):
    clinic = await create_test_clinic(db_session)

    conversation_response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = conversation_response.json()["id"]

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/messages",
        json={
            "role": "user",
            "content": "Hello, I need an appointment.",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["conversation_id"] == conversation_id
    assert data["role"] == "user"
    assert data["content"] == "Hello, I need an appointment."
    assert data["id"]
    assert data["created_at"]


@pytest.mark.asyncio
async def test_list_messages(api_client, db_session):
    clinic = await create_test_clinic(db_session)

    conversation_response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    assert conversation_response.status_code == 201

    conversation_id = conversation_response.json()["id"]

    messages = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "How can I help?"},
    ]

    message_ids = []

    for message in messages:
        response = await api_client.post(
            f"/api/clinics/{clinic.id}/conversations/{conversation_id}/messages",
            json=message,
        )
        assert response.status_code == 201
        message_ids.append(response.json()["id"])

    # Give the messages distinct timestamps to guarantee chronological ordering.
    first_timestamp = datetime(2030, 1, 1, tzinfo=UTC)

    await db_session.execute(
        update(Message)
        .where(Message.id == message_ids[0])
        .values(created_at=first_timestamp)
    )

    await db_session.execute(
        update(Message)
        .where(Message.id == message_ids[1])
        .values(created_at=first_timestamp + timedelta(seconds=1))
    )

    await db_session.flush()

    response = await api_client.get(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/messages"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert [message["content"] for message in data] == [
        "Hello",
        "How can I help?",
    ]


@pytest.mark.asyncio
async def test_cannot_create_empty_message(api_client, db_session):
    clinic = await create_test_clinic(db_session)

    conversation_response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = conversation_response.json()["id"]

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/messages",
        json={"role": "user", "content": "   "},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_cannot_create_message_in_closed_conversation(
    api_client,
    db_session,
):
    clinic = await create_test_clinic(db_session)

    conversation_response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = conversation_response.json()["id"]

    await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/close"
    )

    response = await api_client.post(
        f"/api/clinics/{clinic.id}/conversations/{conversation_id}/messages",
        json={"role": "user", "content": "Are you there?"},
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_cannot_access_messages_from_another_clinic(
    api_client,
    db_session,
):
    clinic_a = await create_test_clinic(db_session)
    clinic_b = await create_test_clinic(db_session)

    conversation_response = await api_client.post(
        f"/api/clinics/{clinic_a.id}/conversations",
        json={"channel": "whatsapp"},
    )
    conversation_id = conversation_response.json()["id"]

    response = await api_client.get(
        f"/api/clinics/{clinic_b.id}/conversations/{conversation_id}/messages"
    )

    assert response.status_code == 404
