import uuid
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, field_validator
from .auth import EmergencyContactIn

Verification = Literal["confirmed_by_professional", "patient_reported", "suspected", "ruled_out"]
Severity = Literal["mild", "moderate", "severe", "life_threatening", "unknown"]


class ConditionIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    key: str | None = Field(default=None, pattern="^[a-z_]{2,40}$")  # picklist key used for cited condition cautions
    verification_status: Verification = "patient_reported"
    notes: str | None = Field(default=None, max_length=1000)


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ()-]{7,20}$")
    date_of_birth: date | None = None
    preferred_language: str | None = Field(default=None, pattern="^(ar|en)$")
    notes: str | None = Field(default=None, max_length=2000)
    conditions: list[ConditionIn] | None = None
    emergency_contact: EmergencyContactIn | None = None

    @field_validator("date_of_birth")
    @classmethod
    def dob(cls, v):
        if v and (v >= date.today() or v.year < 1900):
            raise ValueError("date_of_birth is not plausible")
        return v


class ManualMedicationIn(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    strength: str | None = Field(default=None, max_length=100)
    dosage_form: str | None = Field(default=None, max_length=100)
    active_ingredients: list[str] = Field(default_factory=list, max_length=20)


class PatientMedicationIn(BaseModel):
    medication_id: uuid.UUID | None = None
    custom_name: str | None = Field(default=None, max_length=300)
    status: Literal["current", "previous"] = "current"
    start_date: date | None = None
    end_date: date | None = None
    patient_entered_instructions: str | None = Field(default=None, max_length=1000)


class ScanConfirmIn(BaseModel):
    scan_id: uuid.UUID
    medication_id: uuid.UUID


class AllergyIn(BaseModel):
    medication_name: str | None = Field(default=None, max_length=300)
    active_ingredient: str | None = Field(default=None, max_length=200)
    inactive_ingredient: str | None = Field(default=None, max_length=200)
    reaction_type: str | None = Field(default=None, max_length=200)
    symptoms: str | None = Field(default=None, max_length=2000)
    severity_reported: Severity = "unknown"
    reaction_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    information_source: str | None = Field(default=None, max_length=200)
    verification_status: Verification = "patient_reported"

    def model_post_init(self, _):
        if not (self.medication_name or self.active_ingredient or self.inactive_ingredient):
            raise ValueError("Provide a medication name, active ingredient or inactive ingredient")


class ReactionIn(BaseModel):
    medication_name: str = Field(min_length=1, max_length=300)
    active_ingredient: str | None = Field(default=None, max_length=200)
    taken_on: date | None = None
    what_happened: str = Field(min_length=1, max_length=3000)
    symptoms: list[str] = Field(default_factory=list, max_length=30)
    onset_after: str | None = Field(default=None, max_length=100)
    stopped_medication: bool | None = None
    sought_medical_attention: bool | None = None
    hospitalized: bool | None = None
    recurred: bool | None = None
    confirmed_by_professional: bool | None = None
    severity_reported: Severity = "unknown"


class AllergyCheckIn(BaseModel):
    medication_id: uuid.UUID


class InteractionCheckIn(BaseModel):
    medication_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    include_current: bool = True


class MedicationCheckIn(BaseModel):
    medication_id: uuid.UUID
    confirmed_by_patient: bool = False


class ReportIn(BaseModel):
    language: Literal["ar", "en"] = "en"
    sections: list[Literal["patient", "medications", "allergies", "reactions", "scanned", "interactions"]] = \
        ["patient", "medications", "allergies", "reactions", "scanned", "interactions"]
    medication_id: uuid.UUID | None = None


class ShareIn(BaseModel):
    recipient: str = Field(min_length=2, max_length=200)
    patient_authorization: bool
    sections: list[str] | None = None  # subset of the report's sections
    hours: int | None = Field(default=None, ge=1, le=168)


class ReminderIn(BaseModel):
    patient_medication_id: uuid.UUID
    times_of_day: list[str] = Field(min_length=1, max_length=12)
    frequency: Literal["daily", "weekly", "custom"] = "daily"
    days_of_week: list[int] | None = None
    start_date: date
    end_date: date | None = None
    schedule_source: Literal["prescription", "healthcare_professional"]
    confirm_schedule_from_professional: bool
    patient_entered_instructions: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    timezone: str = "UTC"
    grace_minutes: int = Field(default=60, ge=5, le=720)

    @field_validator("timezone")
    @classmethod
    def tz(cls, v):
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(v)
        except Exception:
            raise ValueError("unknown timezone")
        return v

    @field_validator("times_of_day")
    @classmethod
    def times(cls, v):
        import re
        for t in v:
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t):
                raise ValueError("times must be HH:MM")
        return v

    @field_validator("days_of_week")
    @classmethod
    def dow(cls, v):
        if v and any(d < 0 or d > 6 for d in v):
            raise ValueError("days_of_week must be 0-6")
        return v

    def model_post_init(self, _):
        if not self.confirm_schedule_from_professional:
            raise ValueError("The schedule must be confirmed as taken from a prescription or healthcare professional's instructions")
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date before start_date")
