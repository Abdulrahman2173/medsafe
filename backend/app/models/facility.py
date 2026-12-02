import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, ForeignKey, Text, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.session import Base
from .base import UTCDateTime
from .base import IdMixin, TimestampMixin


class Pharmacy(IdMixin, TimestampMixin, Base):
    __tablename__ = "pharmacies"
    name: Mapped[str] = mapped_column(String(200))
    license_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    emergency_guidance: Mapped[str | None] = mapped_column(Text, nullable=True)  # facility-configured local guidance
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    branches: Mapped[list["PharmacyBranch"]] = relationship(cascade="all, delete-orphan")


class PharmacyBranch(IdMixin, TimestampMixin, Base):
    __tablename__ = "pharmacy_branches"
    pharmacy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(400), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)


class PharmacyStaff(IdMixin, TimestampMixin, Base):
    __tablename__ = "pharmacy_staff"
    __table_args__ = (UniqueConstraint("pharmacy_id", "user_id"),)
    pharmacy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pharmacy_branches.id"), nullable=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(32))


class CounterDevice(IdMixin, TimestampMixin, Base):
    __tablename__ = "counter_devices"
    pharmacy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pharmacy_branches.id"), nullable=True)
    label: Mapped[str] = mapped_column(String(100))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class CommunicationSession(IdMixin, TimestampMixin, Base):
    __tablename__ = "communication_sessions"
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("counter_devices.id"), index=True)
    pharmacy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pharmacies.id"), index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pharmacy_branches.id"), nullable=True, index=True)
    language: Mapped[str] = mapped_column(String(5), default="ar")
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | closed
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    consent_to_store: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    staff_assistance_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    requests: Mapped[list["PatientRequest"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    messages: Mapped[list["CommunicationMessage"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class PatientRequest(IdMixin, TimestampMixin, Base):
    __tablename__ = "patient_requests"
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communication_sessions.id", ondelete="CASCADE"), index=True)
    button_keys: Mapped[list] = mapped_column(JSON)
    free_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    redacted: Mapped[bool] = mapped_column(Boolean, default=False)


class CommunicationMessage(IdMixin, TimestampMixin, Base):
    __tablename__ = "communication_messages"
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("communication_sessions.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(20))  # patient | staff
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="typed")  # typed | speech_to_text
    confirmed_by_sender: Mapped[bool] = mapped_column(Boolean, default=True)
    redacted: Mapped[bool] = mapped_column(Boolean, default=False)


class CommunicationTemplate(IdMixin, TimestampMixin, Base):
    __tablename__ = "communication_templates"
    key: Mapped[str] = mapped_column(String(50), unique=True)
    text_ar: Mapped[str] = mapped_column(String(300))
    text_en: Mapped[str] = mapped_column(String(300))
    category: Mapped[str] = mapped_column(String(30), default="response")
