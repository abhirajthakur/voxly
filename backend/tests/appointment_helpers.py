from datetime import UTC, datetime

from voxly.models import Appointment, Clinic, Doctor, Patient


async def create_appointment_context(session):
    clinic = Clinic(name="Test Clinic", timezone="Asia/Kolkata")
    session.add(clinic)
    await session.flush()

    doctor = Doctor(
        clinic_id=clinic.id,
        first_name="Test",
        last_name="Doctor",
        specialty="General",
    )
    patient = Patient(
        clinic_id=clinic.id,
        first_name="Test",
        last_name="Patient",
        phone="+919000000001",
    )

    session.add_all([doctor, patient])
    await session.flush()

    return clinic, doctor, patient


def make_appointment(clinic, doctor, patient, start, end, status="scheduled"):
    return Appointment(
        clinic_id=clinic.id,
        doctor_id=doctor.id,
        patient_id=patient.id,
        start_at=start,
        end_at=end,
        status=status,
    )


def appointment_time(hour, minute=0):
    return datetime(2026, 12, 9, hour, minute, tzinfo=UTC)
