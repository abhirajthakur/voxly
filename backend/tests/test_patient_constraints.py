import pytest
from sqlalchemy.exc import IntegrityError

from voxly.db.session import SessionFactory
from voxly.models import Clinic, Patient


@pytest.mark.asyncio
async def test_same_phone_is_allowed_in_different_clinics() -> None:
    async with SessionFactory() as session:
        clinic_a = Clinic(name="Clinic A", timezone="Asia/Kolkata")
        clinic_b = Clinic(name="Clinic B", timezone="Asia/Kolkata")

        session.add_all([clinic_a, clinic_b])
        await session.flush()

        session.add_all(
            [
                Patient(
                    clinic_id=clinic_a.id,
                    first_name="Alex",
                    last_name="Sharma",
                    phone="+919876543210",
                ),
                Patient(
                    clinic_id=clinic_b.id,
                    first_name="Alex",
                    last_name="Sharma",
                    phone="+919876543210",
                ),
            ]
        )
        await session.commit()


@pytest.mark.asyncio
async def test_duplicate_phone_is_rejected_within_clinic() -> None:
    async with SessionFactory() as session:
        clinic = Clinic(name="Clinic C", timezone="Asia/Kolkata")
        session.add(clinic)
        await session.flush()

        session.add_all(
            [
                Patient(
                    clinic_id=clinic.id,
                    first_name="Alex",
                    last_name="Sharma",
                    phone="+919876543210",
                ),
                Patient(
                    clinic_id=clinic.id,
                    first_name="Sam",
                    last_name="Verma",
                    phone="+919876543210",
                ),
            ]
        )

        with pytest.raises(IntegrityError):
            await session.commit()

        await session.rollback()
