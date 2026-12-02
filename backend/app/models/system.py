import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, ForeignKey, Text, JSON, Integer, Date, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.database.session import Base
from .base import UTCDateTime
from .base import IdMixin, TimestampMixin


class MedicalReport(IdMixin, TimestampMixin, Base):
    __tablename__ = "medical_reports"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    language: Mapped[str] = mapped_column(String(5))
    sections: Mapped[list] = mapped_column(JSON)
    medication_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("medications.id"), nullable=True)
    pdf_bytes: Mapped[bytes] = mapped_column()
    share_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    share_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    share_recipient: Mapped[str | None] = mapped_column(String(200), nullable=True)
    shared_consent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("consent_records.id"), nullable=True)


class MedicationReminder(IdMixin, TimestampMixin, Base):
    __tablename__ = "medication_reminders"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    patient_medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_medications.id", ondelete="CASCADE"))
    times_of_day: Mapped[list] = mapped_column(JSON)  # ["08:00","20:00"] entered by patient
    frequency: Mapped[str] = mapped_column(String(30), default="daily")  # daily | weekly | custom
    days_of_week: Mapped[list | None] = mapped_column(JSON, nullable=True)
    start_date: Mapped[datetime] = mapped_column(Date)
    end_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    schedule_source: Mapped[str] = mapped_column(String(40))  # prescription | healthcare_professional
    patient_entered_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    grace_minutes: Mapped[int] = mapped_column(Integer, default=60)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")


class ReminderEvent(IdMixin, TimestampMixin, Base):
    __tablename__ = "reminder_events"
    reminder_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medication_reminders.id", ondelete="CASCADE"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(UTCDateTime)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | confirmed | missed
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Notification(IdMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AuditLog(IdMixin, TimestampMixin, Base):
    """Who did what. Never contains health payloads, only identifiers and action names."""
    __tablename__ = "audit_logs"
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)  # no FK: survives user deletion
    actor_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class AccessLog(IdMixin, TimestampMixin, Base):
    """Reads of patient health records by someone other than the patient."""
    __tablename__ = "access_logs"
    accessor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    patient_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    resource: Mapped[str] = mapped_column(String(100))
    purpose: Mapped[str | None] = mapped_column(String(200), nullable=True)
    authorized_by_consent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class ConsentRecord(IdMixin, TimestampMixin, Base):
    __tablename__ = "consent_records"
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(40))  # health_data_processing | report_sharing | counter_session_storage
    granted: Mapped[bool] = mapped_column(Boolean)
    scope: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    text_version: Mapped[str] = mapped_column(String(20), default="v1")


class SystemSetting(Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=True)
