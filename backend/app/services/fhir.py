"""Exports a passport as a FHIR R4 Bundle, the format India's ABDM network is built on.

This follows the base R4 standard. Joining ABDM itself also needs its own profiles, a consent
manager and registration with the National Health Authority.
"""

from typing import Any

from app.models import CheckKind, utc_now
from app.schemas import PassportMedicine, PassportOut, ReadingOut

LOINC = "http://loinc.org"
UNITS = "http://unitsofmeasure.org"


def quantity(value: int, unit: str, code: str) -> dict[str, Any]:
    return {"value": value, "unit": unit, "system": UNITS, "code": code}


def loinc(code: str, display: str) -> dict[str, Any]:
    return {"coding": [{"system": LOINC, "code": code, "display": display}]}


def medicine_statement(medicine: PassportMedicine, patient: str) -> dict[str, Any]:
    period = {"start": medicine.since.isoformat()}
    if medicine.until:
        period["end"] = medicine.until.isoformat()
    statement = {
        "resourceType": "MedicationStatement",
        "id": str(medicine.id),
        "status": "active" if medicine.is_current else "completed",
        "medicationCodeableConcept": {"text": f"{medicine.name} {medicine.strength}".strip()},
        "subject": {"reference": patient},
        "effectivePeriod": period,
        "dosage": [
            {"text": f"{medicine.written_as}, {medicine.food_timing.value.replace('_', ' ')}"}
        ],
    }
    if source := ", ".join(filter(None, (medicine.doctor_name, medicine.hospital))):
        statement["note"] = [{"text": f"Prescribed by {source}"}]
    return statement


def observation(reading: ReadingOut, patient: str) -> dict[str, Any]:
    base = {
        "resourceType": "Observation",
        "id": str(reading.id),
        "status": "final",
        "subject": {"reference": patient},
        "effectiveDateTime": reading.measured_at.isoformat(),
    }
    if reading.kind is CheckKind.BLOOD_SUGAR:
        return base | {
            "code": loinc("2339-0", "Glucose [Mass/volume] in Blood"),
            "valueQuantity": quantity(reading.sugar_mg_dl, "mg/dL", "mg/dL"),
        }
    return base | {
        "code": loinc("85354-9", "Blood pressure panel with all children optional"),
        "component": [
            {
                "code": loinc("8480-6", "Systolic blood pressure"),
                "valueQuantity": quantity(reading.systolic, "mmHg", "mm[Hg]"),
            },
            {
                "code": loinc("8462-4", "Diastolic blood pressure"),
                "valueQuantity": quantity(reading.diastolic, "mmHg", "mm[Hg]"),
            },
        ],
    }


def to_bundle(passport: PassportOut) -> dict[str, Any]:
    patient_url = f"urn:uuid:{passport.patient_id}"
    patient = {
        "resourceType": "Patient",
        "id": str(passport.patient_id),
        "name": [{"text": passport.patient_name}],
    }
    if passport.profile.birth_date:
        patient["birthDate"] = passport.profile.birth_date.isoformat()
    allergies = [
        {
            "resourceType": "AllergyIntolerance",
            "id": f"{passport.patient_id}-allergy-{number}",
            "code": {"text": allergy},
            "patient": {"reference": patient_url},
        }
        for number, allergy in enumerate(passport.profile.allergies, start=1)
    ]
    conditions = [
        {
            "resourceType": "Condition",
            "id": f"{passport.patient_id}-condition-{number}",
            "code": {"text": condition},
            "subject": {"reference": patient_url},
        }
        for number, condition in enumerate(passport.profile.conditions, start=1)
    ]
    statements = [medicine_statement(medicine, patient_url) for medicine in passport.medicines]
    observations = [observation(reading, patient_url) for reading in passport.latest_readings]
    entries = [{"fullUrl": patient_url, "resource": patient}]
    entries += [
        {"resource": resource} for resource in (*allergies, *conditions, *statements, *observations)
    ]
    return {
        "resourceType": "Bundle",
        "type": "collection",
        "timestamp": utc_now().isoformat(),
        "entry": entries,
    }
